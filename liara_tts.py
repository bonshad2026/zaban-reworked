import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI


def main():
    project = Path(__file__).resolve().parent
    load_dotenv(project / '.ai.env')
    required = ('LIARA_TTS_API_KEY', 'LIARA_TTS_BASE_URL', 'TTS_MODEL_NAME', 'TTS_VOICE')
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise SystemExit(f"Missing settings in .ai.env: {', '.join(missing)}")

    output = project / 'speech.pcm'
    with OpenAI(
        api_key=os.environ['LIARA_TTS_API_KEY'],
        base_url=os.environ['LIARA_TTS_BASE_URL'],
        timeout=45.0,
        max_retries=0,
    ) as client:
        with client.audio.speech.with_streaming_response.create(
            model=os.environ['TTS_MODEL_NAME'],
            voice=os.environ['TTS_VOICE'],
            input='Hello! This audio was generated using Gemini TTS through Liara on Python.',
            response_format='pcm',
        ) as response:
            response.stream_to_file(output)

    print(f'Audio saved to {output}')


if __name__ == '__main__':
    main()
