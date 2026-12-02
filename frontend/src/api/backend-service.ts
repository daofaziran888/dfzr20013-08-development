import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type { ActionResult, EntryRow, OverviewResult, PageResult, SlotReport } from '@/data/types'

export { moduleMeta }

async function postJson<T = ActionResult>(
  path: string,
  body: Record<string, unknown>,
): Promise<T> {
  const response = await request(path, {
    method: 'POST',
    body: JSON.stringify(body),
  })
  return await response.json()
}

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function getEntry(key: string, id: number): Promise<EntryRow> {
  const response = await request(`/api/${key}/${id}`)
  if (!response.ok) throw new Error('记录读取失败')
  return await response.json()
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

// ------------------------------------------------------------ 接妆档位核验接口
export type VerifyResult = ActionResult & {
  entry?: { entry: EntryRow; report: SlotReport } | null
}

export function verifySlots(voucherId: number, moment: string): Promise<VerifyResult> {
  return postJson<VerifyResult>(`/api/makeup/vouchers/${voucherId}/verify`, { 核验时刻: moment || null })
}

export function confirmSlots(voucherId: number, moment: string, remark = ''): Promise<VerifyResult> {
  return postJson<VerifyResult>(`/api/makeup/vouchers/${voucherId}/confirm-slots`, {
    核验时刻: moment || null,
    remark,
  })
}

export function startStep(voucherId: number, step: string, moment: string): Promise<ActionResult> {
  return postJson(`/api/makeup/vouchers/${voucherId}/steps/start`, {
    步骤: step,
    开工时刻: moment || null,
  })
}

export function completeStep(voucherId: number, step: string, moment: string): Promise<ActionResult> {
  return postJson(`/api/makeup/vouchers/${voucherId}/steps/complete`, {
    步骤: step,
    开工时刻: moment || null,
  })
}

export function rescheduleStep(
  voucherId: number,
  step: string,
  plannedStart: string,
  plannedEnd = '',
): Promise<ActionResult> {
  return postJson(`/api/makeup/vouchers/${voucherId}/steps/reschedule`, {
    步骤: step,
    计划开工: plannedStart,
    计划完工: plannedEnd || null,
  })
}

export function addArtistBooking(payload: {
  化妆师: string
  开始: string
  耗时分钟: number
  事由: string
}): Promise<ActionResult> {
  return postJson('/api/makeup/artists/bookings', payload)
}

export function notifyRepair(
  fittingId: number,
  payload: { 返修说明: string; 可取件时刻: string },
): Promise<ActionResult> {
  return postJson(`/api/dress_fitting/${fittingId}/repair`, {
    返修说明: payload.返修说明,
    可取件时刻: payload.可取件时刻 || null,
  })
}

export function confirmPickup(
  fittingId: number,
  payload: { 取件时刻: string; 取件人员: string; 关联接妆凭单: number | null },
): Promise<ActionResult> {
  return postJson(`/api/dress_fitting/${fittingId}/pickup`, payload)
}
