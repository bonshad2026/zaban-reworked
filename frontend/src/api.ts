export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch('/api' + path, options);
  if (!response.ok) throw new Error(String(response.status));
  return response.status === 204 ? undefined as T : response.json();
}
