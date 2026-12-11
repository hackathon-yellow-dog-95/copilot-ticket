import { api } from './api.js'

// Agents from the Agent-only User list. Deactivated Agents can't be assigned new
// Tickets but may still be the Assignee of older ones, so callers choose explicitly.
export async function fetchAgents({ includeDeactivated }) {
  const users = await api('/users')
  return users.filter((u) => u.role === 'agent' && (includeDeactivated || !u.deactivated))
}
