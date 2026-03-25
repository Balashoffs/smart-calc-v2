import client from './client'

export async function checkHealth() {
  return (await client.get('/ollama/health')).data
}

export async function extract(name: string) {
  return (await client.post('/ollama/extract', { name })).data
}
