import client from './client'
export const getSettings = async () => (await client.get('/settings')).data
export const updateSettings = async (data: object) => (await client.put('/settings', data)).data
