import { writeFile } from 'node:fs/promises';
import { env, loadEnvFile } from 'node:process';

async function main() {
  loadEnvFile(new URL('.ai.env', import.meta.url));
  const required = ['LIARA_TTS_API_KEY', 'LIARA_TTS_BASE_URL', 'TTS_MODEL_NAME'];
  const missing = required.filter((name) => !env[name]?.trim());
  if (missing.length) throw new Error(`Missing settings in .ai.env: ${missing.join(', ')}`);

  const format = env.TTS_RESPONSE_FORMAT || 'pcm';
  if (!['pcm', 'mp3'].includes(format)) throw new Error('Use pcm or mp3 for TTS_RESPONSE_FORMAT.');
  const voice = env.TTS_VOICE?.trim();
  const response = await fetch(`${env.LIARA_TTS_BASE_URL.replace(/\/+$/, '')}/audio/speech`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${env.LIARA_TTS_API_KEY}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      model: env.TTS_MODEL_NAME,
      ...(voice ? { voice } : {}),
      input: process.argv.slice(2).join(' ') || "Nice work! Let's try that one more time.",
      response_format: format,
    }),
    signal: AbortSignal.timeout(45_000),
  });

  if (!response.ok) {
    const details = await response.json().catch(() => null);
    const code = details?.error?.code;
    throw new Error(`Liara HTTP ${response.status}${code ? ` (${code})` : ''}`);
  }

  const contentType = response.headers.get('content-type') ?? '';
  if (!/^(audio\/|application\/octet-stream\b)/i.test(contentType)) {
    throw new Error('Liara did not return audio.');
  }
  const audio = Buffer.from(await response.arrayBuffer());
  if (!audio.length) throw new Error('Liara returned empty audio.');
  const filename = `speech.${format}`;
  await writeFile(new URL(filename, import.meta.url), audio);
  console.log(`Audio saved to ${filename}`);
}

main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
