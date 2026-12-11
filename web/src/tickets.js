export const STATUS_LABELS = { open: 'Open', in_progress: 'In Progress', resolved: 'Resolved', closed: 'Closed' }
export const PRIORITY_LABELS = { low: 'Low', medium: 'Medium', high: 'High', urgent: 'Urgent' }

export const ticketNumber = (number) => `#${number}`
export const formatTime = (iso) => new Date(iso).toLocaleString()

// Mirrors the API's Status rules so the detail page only offers permitted actions:
// Agents may set any Status, the Requester may Reopen or Close, and Closed is terminal.
export function statusActions(ticket, user) {
  if (!user || ticket.status === 'closed') return []
  const isAgent = user.role === 'agent'
  const isRequester = ticket.requester.id === user.id
  const actions = []
  const offer = (status, label) => {
    if (status !== ticket.status && !actions.some((a) => a.status === status)) actions.push({ status, label })
  }
  if (isAgent) {
    offer('open', ticket.status === 'resolved' ? 'Reopen' : 'Move to Open')
    offer('in_progress', 'Start progress')
    offer('resolved', 'Resolve')
  } else if (isRequester && ticket.status === 'resolved') {
    offer('open', 'Reopen')
  }
  if (isAgent || isRequester) offer('closed', 'Close')
  return actions
}
