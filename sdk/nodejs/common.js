import { randomUUID } from 'node:crypto'
import { EventEmitter } from 'node:events'
import { API_CONTRACTS } from './contracts.js'

export const API_ACTIONS = Object.freeze(Object.keys(API_CONTRACTS))
export const EVENT_PERMISSIONS = Object.freeze([
  'group_message',
  'friend_message',
  'group_event',
  'friend_event',
  'bot_online',
  'bot_offline',
  'system_event',
  'official_interaction',
  'official_guild'
])

export class SDKError extends Error {
  constructor(message, details = {}) { super(message); this.name = 'SDKError'; Object.assign(this, details) }
}

export function permissions(value = {}) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new TypeError('permissions must be an object')
  for (const key of Object.keys(value)) if (!EVENT_PERMISSIONS.includes(key) || typeof value[key] !== 'boolean') throw new TypeError(`Invalid event permission: ${key}`)
  return { ...value }
}

export function identity(options) {
  for (const key of ['name', 'version', 'author']) if (typeof options[key] !== 'string' || !options[key].trim()) throw new TypeError(`${key} is required`)
  return { name: options.name, version: options.version, author: options.author, permissions: permissions(options.permissions) }
}

export function validate(action, params, transport) {
  if (!Object.hasOwn(API_CONTRACTS, action)) throw new TypeError(`Unknown action: ${action}`)
  const contract = API_CONTRACTS[action]
  const removed = () => new SDKError('该 API 已移除，暂不支持调用', { code: 'API_REMOVED', status: 'removed', action, uncertain: false })
  if (contract.removed) throw removed()
  if (!params || typeof params !== 'object' || Array.isArray(params)) throw new TypeError('API params must be an object; positional arguments are not supported')
  const value = JSON.parse(JSON.stringify(params))
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new TypeError('API params must serialize to an object')
  if (contract.allowedOperations && !contract.allowedOperations.includes(value.operation)) throw removed()
  if (Object.hasOwn(value, 'client_type')) throw new TypeError('client_type is no longer supported; use protocol_id')
  if (['node_id', 'nodeId', 'node'].some(key => Object.hasOwn(value, key))) throw new TypeError('Node selectors are no longer supported')
  if ((action === 'add_account' || action === 'update_account') && ['device_profile_id', 'deviceProfileId', 'device_profile', 'deviceProfile'].some(key => Object.hasOwn(value, key))) throw new TypeError('Device profile selectors are no longer supported; device profiles are managed automatically')
  if (['proxy', 'proxyEnabled', 'proxy_enabled', 'proxyType', 'proxy_type', 'proxy_url', 'proxyUrl', 'proxyHost', 'proxyPort', 'proxyUsername', 'proxyPassword', 'proxy_host', 'proxy_port', 'proxy_username', 'proxy_password'].some(key => Object.hasOwn(value, key))) throw new TypeError('Proxy routing is no longer supported')
  if (API_CONTRACTS[action].transport === 'ipc' && transport !== 'ipc') throw new TypeError(`${action} is only available to managed IPC plugins`)
  for (const key of ['self_id', 'protocol_id']) if (Object.hasOwn(value, key) && (!Number.isSafeInteger(value[key]) || value[key] < 0)) throw new TypeError(`${key} must be a non-negative safe integer`)
  return value
}

export function createReplyHelper(call) {
  const msgSeqMap = new Map()
  const nextSeq = msgId => {
    if (!msgId) return 1
    const seq = (msgSeqMap.get(msgId) || 0) + 1
    msgSeqMap.set(msgId, seq)
    if (msgSeqMap.size > 4096) {
      const oldest = msgSeqMap.keys().next().value
      msgSeqMap.delete(oldest)
    }
    return seq
  }

  return function reply(event, content, options = {}) {
    if (!event || typeof event !== 'object') throw new TypeError('event object is required for reply()')
    const isOfficial = event.platform === 'official_bot' || event.protocol_id === 9 || event.protocol_id === 10
    if (isOfficial) {
      const scope = event.scope || (event.group_openid ? 'group' : event.channel_id ? 'channel' : event.guild_id ? 'direct' : 'c2c')
      const target = event.target || (scope === 'group' ? event.group_openid : scope === 'channel' ? event.channel_id : scope === 'direct' ? event.guild_id : event.user_openid)
      if (!target) throw new TypeError('Official Bot event is missing target OpenID/channel ID')
      const msgId = event.msg_id || event.message_id || event.official?.d?.id
      const payload = typeof content === 'string'
        ? { content, msg_type: 0 }
        : (content && typeof content === 'object' ? { ...content } : { content: String(content ?? ''), msg_type: 0 })
      if (msgId && payload.msg_id === undefined) payload.msg_id = msgId
      if (msgId && payload.msg_seq === undefined && (scope === 'group' || scope === 'c2c')) {
        payload.msg_seq = nextSeq(msgId)
      }
      const params = { scope, target, payload }
      if (Number.isSafeInteger(event.self_id) && event.self_id > 0) params.self_id = event.self_id
      else if (typeof event.app_id === 'string' && event.app_id) params.app_id = event.app_id
      if (Number.isSafeInteger(event.protocol_id)) params.protocol_id = event.protocol_id
      return call('ob_send_message', params, options)
    }
    const segments = typeof content === 'string'
      ? [{ type: 'text', data: { text: content } }]
      : Array.isArray(content) ? content : [content]
    if (event.post_type === 'group_message') {
      return call('send_group_msg', { self_id: event.self_id, protocol_id: event.protocol_id, group_id: event.group_id, message: segments }, options)
    }
    if (event.post_type === 'group_temp_message') {
      return call('send_group_temp_msg', { self_id: event.self_id, protocol_id: event.protocol_id, group_id: event.group_id, user_id: event.sender?.user_id ?? event.user_id, message: segments }, options)
    }
    if (event.post_type === 'friend_message') {
      return call('send_private_msg', { self_id: event.self_id, protocol_id: event.protocol_id, user_id: event.sender?.user_id ?? event.user_id, message: segments }, options)
    }
    throw new TypeError(`Unsupported event post_type for reply(): ${event.post_type}`)
  }
}

export function actionMethods(target, call) {
  for (const action of API_ACTIONS) Object.defineProperty(target, action, { value: (params = {}, options = {}) => call(action, params, options), enumerable: true })
  Object.defineProperty(target, 'reply', { value: createReplyHelper(call), enumerable: true })
  return target
}

export function timeoutValue(value = 30000) {
  if (!Number.isSafeInteger(value) || value <= 0 || value > 2147483647) throw new TypeError('timeoutMs must be a positive integer')
  return value
}

export function result(message) {
  if (message.ok === true) return message.data
  throw new SDKError(message.error || 'Action failed', {
    response: message,
    code: message.code,
    status: message.status,
    requiredLevel: message.requiredLevel,
    currentLevel: message.currentLevel,
    errCode: message.errCode,
    officialResponse: message.official_response
  })
}

export class Session extends EventEmitter {
  constructor(transport) { super(); this.transport = transport; this.ready = false; this.pending = new Map(); this.sender = null; actionMethods(this, (...args) => this.call(...args)) }
  notify(name, value) {
    for (const listener of this.rawListeners(name)) {
      try { Promise.resolve(listener.call(this, value)).catch(() => {}) } catch { /* User handlers do not own the transport lifetime. */ }
    }
  }
  call(action, params = {}, options = {}) {
    let value, timeoutMs
    try { value = validate(action, params, this.transport); timeoutMs = timeoutValue(options.timeoutMs); if (!this.ready) throw new SDKError('Connection is not ready'); if (options.signal?.aborted) throw new SDKError('Request aborted', { code: 'ABORTED', uncertain: false }) } catch (e) { return Promise.reject(e) }
    const id = randomUUID()
    return new Promise((resolve, reject) => {
      const finish = (error, data) => { const p = this.pending.get(id); if (!p) return; clearTimeout(p.timer); options.signal?.removeEventListener('abort', p.abort); this.pending.delete(id); error ? reject(error) : resolve(data) }
      const abort = () => finish(new SDKError('Stopped waiting; request may have executed', { code: 'ABORTED', uncertain: true }))
      const timer = setTimeout(() => finish(new SDKError('Action timed out; check actual state before retrying', { code: 'TIMEOUT', uncertain: true })), timeoutMs)
      this.pending.set(id, { finish, timer, abort }); options.signal?.addEventListener('abort', abort, { once: true })
      try { this.sender({ type: 'action', id, action, params: value }, error => { if (error) finish(new SDKError('Transport write failed; request may have executed', { code: 'TRANSPORT', uncertain: true })) }) } catch { finish(new SDKError('Transport write failed; request may have executed', { code: 'TRANSPORT', uncertain: true })) }
    })
  }
  receive(message) {
    if (!message || typeof message !== 'object') throw new SDKError('Invalid response envelope')
    if (message.type === 'action_result') {
      const p = this.pending.get(message.id); if (!p) return
      try { p.finish(null, result(message)) } catch (error) { p.finish(error) }
    } else if (message.type === 'event' && message.data && typeof message.data === 'object') {
      this.notify('event', message.data)
      if (typeof message.data.post_type === 'string' && message.data.post_type !== 'event') this.notify(message.data.post_type, message.data)
    }
  }
  disconnect(error = new SDKError('Connection closed; pending requests were not replayed', { code: 'DISCONNECTED', uncertain: true })) {
    this.ready = false
    for (const p of [...this.pending.values()]) p.finish(error)
    this.notify('disconnected', error)
  }
}
