import client from './client'

export async function getSessions() {
  return (await client.get('/specs/sessions')).data
}

export async function uploadSpec(file: File) {
  const form = new FormData()
  form.append('file', file)
  return (await client.post('/specs/sessions', form)).data
}

export async function getSession(id: number) {
  return (await client.get(`/specs/sessions/${id}`)).data
}

export async function runStage(sessionId: number, stage: number) {
  return (await client.post(`/specs/sessions/${sessionId}/stage/${stage}`)).data
}

export async function rerun(sessionId: number, stage: number) {
  return (await client.post(`/specs/sessions/${sessionId}/rerun`, { stage })).data
}

export async function saveCleanMd(sessionId: number, content: string) {
  return (await client.put(`/specs/sessions/${sessionId}/md/clean`, { content })).data
}

export async function getRows(sessionId: number, page = 1) {
  return (await client.get(`/specs/sessions/${sessionId}/rows`, { params: { page } })).data
}

export async function patchRow(sessionId: number, rowId: number, data: object) {
  return (await client.patch(`/specs/sessions/${sessionId}/rows/${rowId}`, data)).data
}

export async function deleteRow(sessionId: number, rowId: number) {
  await client.delete(`/specs/sessions/${sessionId}/rows/${rowId}`)
}

export async function finishSession(sessionId: number) {
  return (await client.post(`/specs/sessions/${sessionId}/finish`)).data
}

export async function deleteSession(sessionId: number) {
  await client.delete(`/specs/sessions/${sessionId}`)
}

export async function downloadMd(sessionId: number) {
  return client.get(`/specs/sessions/${sessionId}/download/md`, { responseType: 'blob' })
}

export async function downloadXlsx(sessionId: number) {
  return client.get(`/specs/sessions/${sessionId}/download/xlsx`, { responseType: 'blob' })
}
