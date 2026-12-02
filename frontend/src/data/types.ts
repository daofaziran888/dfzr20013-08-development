/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean | unknown[] | null
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
  entry?: Record<string, unknown> | null
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: boolean; abnormal: number }[]
}

/** 接妆凭单里的单个造型步骤。 */
export type MakeupStep = {
  步骤: string
  耗时分钟: number
  需要礼服: boolean
  独立完成: boolean
  化妆师: string
  本人完成: boolean
  计划开工: string | null
  计划完工: string | null
  状态: '未开始' | '进行中' | '已完成'
  实际开工: string | null
  实际完工: string | null
  换档记录: Record<string, unknown>[]
  签收快照: {
    步骤: string
    耗时分钟: number
    需要礼服: boolean
    独立完成: boolean
    化妆师: string
  }
}

export type SlotConflict = {
  化妆师: string
  开始: string
  结束: string
  事由: string
  来源: string
} | null

export type SlotReportItem = {
  步骤: string
  耗时分钟: number
  需要礼服: boolean
  独立完成: boolean
  化妆师: string
  本人完成: boolean
  状态: string
  可兑现: boolean
  当前可开工: boolean
  计划开工: string | null
  计划完工: string | null
  礼服卡口: string | null
  占用冲突: SlotConflict
  阻塞原因: string[]
}

export type SlotReport = {
  核验时刻: string
  化妆师到店: string
  礼服取件确认: string | null
  返修预计可取件: string | null
  可到位步骤: string[]
  当前可开工步骤: string[]
  独立可做发型: string[]
  礼服受限步骤: string[]
  建议取件不早于: string | null
  化妆师占用区间: Exclude<SlotConflict, null>[]
  步骤: SlotReportItem[]
}

export type VoucherRow = EntryRow & {
  化妆师: string
  化妆师到店: string
  礼服试穿编号: number
  档位状态: string
  核验时刻: string | null
  接妆步骤: MakeupStep[]
  外部预约: { 化妆师: string; 开始: string; 结束: string; 事由: string }[]
}

export type FittingRow = EntryRow & {
  礼服款式: string
  取件时间: string
  返修状态: string
  返修可取件: string | null
  取件确认时刻: string | null
  取件人员: string
  关联接妆凭单: number[]
}
