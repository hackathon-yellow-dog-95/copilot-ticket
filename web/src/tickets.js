export const STATUS_LABELS = { open: 'Open', in_progress: 'In Progress', resolved: 'Resolved', closed: 'Closed' }
export const PRIORITY_LABELS = { low: 'Low', medium: 'Medium', high: 'High', urgent: 'Urgent' }

export const ticketNumber = (number) => `#${number}`
export const formatTime = (iso) => new Date(iso).toLocaleString()
