import test from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { once } from 'node:events'
import { createHTTPAPI, API_ACTIONS, EVENT_PERMISSIONS, SDKError } from '../index.js'

test('Unified v3.1 Node SDK includes all QQ Official Bot API v2 (v1.55.0) ob_* actions and permissions', () => {
  assert.ok(API_ACTIONS.includes('ob_send_message'))
  assert.ok(API_ACTIONS.includes('ob_send_stream_message'))
  assert.ok(API_ACTIONS.includes('ob_get_group_announces'))
  assert.ok(API_ACTIONS.includes('ob_ack_interaction'))
  assert.ok(API_ACTIONS.includes('ob_set_menu'))
  assert.ok(API_ACTIONS.includes('ob_create_panel'))
  assert.ok(EVENT_PERMISSIONS.includes('official_interaction'))
  assert.ok(EVENT_PERMISSIONS.includes('official_guild'))
})

test('Unified reply() routes Official Bot with auto-incrementing msg_seq, Android/Linux natively, and surfaces officialResponse on error', async (t) => {
  const calls = []
  let failNext = false
  const srv = createServer((req, res) => {
    const chunks = []
    req.on('data', c => chunks.push(c))
    req.on('end', () => {
      const action = req.url.replace(/^\/api\//, '')
      const body = JSON.parse(Buffer.concat(chunks).toString('utf8'))
      calls.push({ action, body })
      res.setHeader('Content-Type', 'application/json')
      if (failNext) {
        failNext = false
        res.statusCode = 403
        res.end(JSON.stringify({
          ok: false,
          error: '官方接口拒绝',
          official_response: { http_status: 403, body: { code: 304023 }, trace_id: 'tr-node-1' }
        }))
        return
      }
      res.end(JSON.stringify({ ok: true, data: { id: 'ok-1' } }))
    })
  })
  srv.listen(0, '127.0.0.1')
  await once(srv, 'listening')
  t.after(() => srv.close())
  const { port } = srv.address()

  const api = createHTTPAPI({ url: `http://127.0.0.1:${port}`, token: 'tok' })

  // 1. Official Bot event -> auto routes to ob_send_message with msg_seq 1, then 2!
  const obEvent = {
    post_type: 'group_message',
    platform: 'official_bot',
    self_id: 102000001,
    protocol_id: 9,
    scope: 'group',
    group_openid: 'GRP_1',
    msg_id: 'M_123'
  }
  await api.reply(obEvent, '第一次回复')
  await api.reply(obEvent, { msg_type: 2, markdown: { content: '# 第二次回复' } })
  assert.equal(calls[0].action, 'ob_send_message')
  assert.equal(calls[0].body.payload.msg_id, 'M_123')
  assert.equal(calls[0].body.payload.msg_seq, 1)
  assert.equal(calls[1].action, 'ob_send_message')
  assert.equal(calls[1].body.payload.msg_seq, 2)
  assert.equal(calls[1].body.payload.msg_type, 2)

  // 2. Android event -> auto routes to send_group_msg!
  await api.reply({ post_type: 'group_message', platform: 'android', self_id: 12345678, protocol_id: 0, group_id: 999888 }, '你好安卓群')
  assert.equal(calls[2].action, 'send_group_msg')
  assert.equal(calls[2].body.group_id, 999888)
  assert.deepEqual(calls[2].body.message, [{ type: 'text', data: { text: '你好安卓群' } }])

  // 3. Direct ob_get_group_announces typed method
  await api.ob_get_group_announces({ self_id: 102000001, scope: 'group', target: 'GRP_1' })
  assert.equal(calls[3].action, 'ob_get_group_announces')

  // 4. SDKError surfaces officialResponse
  failNext = true
  await assert.rejects(
    () => api.ob_send_message({ self_id: 102000001, scope: 'group', target: 'GRP_1', payload: { content: 'x', msg_type: 0 } }),
    err => err instanceof SDKError && err.officialResponse?.trace_id === 'tr-node-1' && err.officialResponse?.http_status === 403
  )
})
