import asyncio
import base64
import json
import os
import sys
import websockets
import ssl

from pharmacy_functions import FUNCTION_MAP
from dotenv import load_dotenv

load_dotenv()


def sts_connect():
  # you can run export DEEPGRAM_API_KEY="your key" in your terminal to set your API key.
  api_key = os.getenv('DEEPGRAM_API_KEY')
  if not api_key:
      raise ValueError("DEEPGRAM_API_KEY environment variable is not set")

  sts_ws = websockets.connect(
      "wss://agent.deepgram.com/v1/agent/converse",
      subprotocols=["token", api_key]
  )
  return sts_ws



def load_config():
    with open("config.json", "r") as f:
        return json.load(f)


async def handle_barge_in(decoded, twilio_ws, streamSid):
    if decoded["type"] == "UserStartedSpeaking":
        clear_message = {
            "event": "clear",
            "streamSid": streamSid,
        }
        await twilio_ws.send(json.dumps(clear_message))


def execute_function_call(func_name, arguments):
    if func_name in FUNCTION_MAP:
        result = FUNCTION_MAP[func_name](**arguments)
        print(f"Function call result: {result}")
        return result
    else:
        result = {"error": f"Unknown function: {func_name}"}
        print(result)
        return result

def create_function_call_response(func_id, func_name, result):
    return {
        "type": "FunctionCallResponse",
        "id": func_id,
        "name": func_name,
        "content": json.dumps(result)
    }


async def handle_function_call_request(decoded, sts_ws):
    try:
        for function_call in decoded["functions"]:
            func_name = function_call["name"]
            func_id = function_call["id"]
            arguments = json.loads(function_call["arguments"])

            print(f"Function call: {func_name} (ID: {func_id}), arguments: {arguments}")

            result = execute_function_call(func_name, arguments)

            function_result = create_function_call_response(func_id, func_name, result)
            await sts_ws.send(json.dumps(function_result))
            print(f"Sent function result: {function_result}")

    except Exception as e:
        print(f"Error calling function: {e}")
        error_result = create_function_call_response(
            func_id if "func_id" in locals() else "unknown",
            func_name if "func_name" in locals() else "unknown",
            {"error": f"Function call failed with: {str(e)}"}
        )
        await sts_ws.send(json.dumps(error_result))


async def handle_text_message(decoded, twilio_ws, sts_ws, streamSid):
    await handle_barge_in(decoded, twilio_ws, streamSid)
    # TODO: handle function calling

    if decoded["type"] == "FunctionCallRequest":
        await handle_function_call_request(decoded, sts_ws)



async def sts_sender(sts_ws, audio_queue):
    print("sts_sender started")
    try:
        while True:
            chunk = await audio_queue.get()
            await sts_ws.send(chunk)
    except Exception as e:
        print(f"sts_sender error: {e}")


async def sts_receiver(sts_ws, twilio_ws, streamSid_queue):
    print("sts_receiver started")
    streamSid = await streamSid_queue.get()

    try:
        async for message in sts_ws:
            if type(message) is str:
                print(f"Received text message: {message}")
                decoded = json.loads(message)
                await handle_text_message(decoded, twilio_ws, sts_ws, streamSid)
                continue

            # Audio data from Deepgram
            raw_mulaw = message

            # Encode to base64 for Twilio
            media_message = {
                "event": "media",
                "streamSid": streamSid,
                "media": {"payload": base64.b64encode(raw_mulaw).decode("ascii")},
            }

            await twilio_ws.send(json.dumps(media_message))
    except Exception as e:
        print(f"sts_receiver error: {e}")


async def twilio_receiver(twilio_ws, audio_queue, streamSid_queue):
    BUFFER_SIZE = 20 * 160
    inbuffer = bytearray(b"")

    try:
        async for message in twilio_ws:
            try:
                data = json.loads(message)
                event = data["event"]

                if event == "start":
                    print("Got our streamSid")
                    streamSid = data["start"]["streamSid"]
                    streamSid_queue.put_nowait(streamSid)
                elif event == "connected":
                    print("Twilio connected")
                    continue
                elif event == "media":
                    media = data["media"]
                    chunk = base64.b64decode(media["payload"])
                    if media["track"] == "inbound":
                        inbuffer.extend(chunk)
                elif event == "stop":
                    print("Twilio stopped")
                    break

                while len(inbuffer) >= BUFFER_SIZE:
                    chunk = inbuffer[:BUFFER_SIZE]
                    audio_queue.put_nowait(chunk)
                    inbuffer = inbuffer[BUFFER_SIZE:]
            except Exception as e:
                print(f"Error processing Twilio message: {e}")
                break
    except Exception as e:
        print(f"twilio_receiver error: {e}")


async def twilio_handler(twilio_ws):
    audio_queue = asyncio.Queue()
    streamSid_queue = asyncio.Queue()

    try:
        async with sts_connect() as sts_ws:
            print("Connected to Deepgram")

            # Send configuration
            config_message = load_config()
            await sts_ws.send(json.dumps(config_message))
            print("Sent config to Deepgram")

            # Run all tasks concurrently
            await asyncio.gather(
                sts_sender(sts_ws, audio_queue),
                sts_receiver(sts_ws, twilio_ws, streamSid_queue),
                twilio_receiver(twilio_ws, audio_queue, streamSid_queue),
                return_exceptions=True
            )
    except Exception as e:
        print(f"Error in twilio_handler: {e}")
    finally:
        await twilio_ws.close()


async def main():
    print("Starting server...")
    async with websockets.serve(twilio_handler, "localhost", 5000):
        print("Listening on localhost:5000...")
        await asyncio.Future()


if __name__ == '__main__':
    asyncio.run(main())