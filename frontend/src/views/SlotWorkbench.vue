<template>
  <section class="page slot-page">
    <header class="page-head">
      <div>
        <h2>接妆档位核验</h2>
        <p class="page-desc">
          化妆师当班签收接妆凭单，凭礼服试穿回执核对各步骤实际可到位时间：需穿礼服的造型不早于取件确认，
          能独立完成的发型逐项标明，同一化妆师重叠时段不接两个必须本人完成的工作。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" type="button" @click="showBooking = true">登记外部预约</button>
        <button class="btn primary" type="button" @click="reload()">刷新数据</button>
      </div>
    </header>

    <p v-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>
    <p v-if="noticeMessage" class="notice-text" role="status">{{ noticeMessage }}</p>

    <div class="slot-layout">
      <!-- 左：接妆凭单 -->
      <div class="slot-col">
        <h3 class="col-title">妆发接妆凭单（关联衣件与当班化妆师）</h3>
        <article
          v-for="voucher in vouchers"
          :key="String(voucher.id)"
          class="voucher-card"
          :class="{ active: selectedId === voucher.id }"
        >
          <header class="voucher-head" @click="select(voucher.id)">
            <div>
              <strong>凭单 {{ voucher.登记编号 }}（#{{ voucher.id }}）</strong>
              <span class="tag" :data-state="String(voucher.档位状态)">{{ voucher.档位状态 }}</span>
            </div>
            <p class="muted">
              化妆师 {{ voucher.化妆师 }} ｜ {{ voucher.化妆师到店 }} 到店 ｜ 礼服试穿单 #{{ voucher.礼服试穿编号 }}
            </p>
          </header>

          <div v-if="selectedId === voucher.id" class="voucher-body">
            <div class="verify-bar">
              <label>
                核验时刻
                <input v-model="verifyMoment" data-testid="verify-moment" type="time" />
              </label>
              <button class="btn primary" type="button" :disabled="busy" @click="runVerify(voucher.id)">
                核验可到位档位
              </button>
              <button class="btn" type="button" :disabled="busy" @click="runConfirm(voucher.id)">
                确认并写回档位
              </button>
            </div>

            <div v-if="report" class="report-summary">
              <p>
                核验时刻 <b>{{ report.核验时刻 }}</b> ｜ 礼服取件确认
                <b :class="{ blocked: !report.礼服取件确认 }">
                  {{ report.礼服取件确认 ?? '未确认' }}
                </b>
                ｜ 返修预计可取件 <b>{{ report.返修预计可取件 ?? '—' }}</b>
              </p>
              <ul class="chip-row">
                <li class="chip ok">当前可开工：{{ report.当前可开工步骤.join('、') || '无' }}</li>
                <li class="chip info">独立可做发型：{{ report.独立可做发型.join('、') || '无' }}</li>
                <li class="chip warn">礼服受限：{{ report.礼服受限步骤.join('、') || '无' }}</li>
                <li class="chip neutral">建议取件不早于：{{ report.建议取件不早于 ?? '—' }}</li>
              </ul>
              <p v-if="report.化妆师占用区间.length" class="muted">
                化妆师占用：
                <span v-for="(item, i) in report.化妆师占用区间" :key="i">
                  {{ item.开始 }}-{{ item.结束 }} {{ item.事由 }}（{{ item.来源 }}）；
                </span>
              </p>
            </div>

            <table class="data-table step-table">
              <thead>
                <tr>
                  <th>步骤（签收保留）</th><th>耗时</th><th>承担人</th><th>开工条件</th>
                  <th>计划档位</th><th>状态</th><th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="step in voucher.接妆步骤" :key="step.步骤" :data-step-status="step.状态">
                  <td>
                    {{ step.步骤 }}
                    <span v-if="step.需要礼服" class="flag dress">需礼服</span>
                    <span v-if="step.独立完成" class="flag solo">可独立</span>
                    <span v-if="step.本人完成" class="flag self">须本人</span>
                  </td>
                  <td>{{ step.耗时分钟 }} 分钟</td>
                  <td>{{ step.化妆师 }}</td>
                  <td>
                    <span v-if="step.需要礼服" class="cond dress">取件确认后</span>
                    <span v-else class="cond ok">到店即可</span>
                    <span v-if="reportBlock(step.步骤)?.占用冲突" class="cond blocked">
                      占用冲突
                    </span>
                  </td>
                  <td>
                    <template v-if="step.计划开工">
                      {{ step.计划开工 }}-{{ step.计划完工 }}
                    </template>
                    <span v-else class="muted">待排档</span>
                  </td>
                  <td>{{ step.状态 }}</td>
                  <td class="row-actions">
                    <template v-if="step.状态 === '未开始'">
                      <button class="link" type="button" @click="onStart(voucher.id, step)">开工</button>
                      <button class="link" type="button" @click="openReschedule(step)">换档</button>
                    </template>
                    <button
                      v-else-if="step.状态 === '进行中'"
                      class="link"
                      type="button"
                      @click="onComplete(voucher.id, step)"
                    >
                      完工
                    </button>
                    <span v-else class="muted">已锁定</span>
                  </td>
                </tr>
              </tbody>
            </table>
            <p v-if="voucher.接妆步骤?.some((s) => s.换档记录?.length)" class="muted small">
              换档仅作用于未开始步骤；每个步骤的签收快照保留原始步骤、耗时与化妆师。
            </p>
          </div>
        </article>
      </div>

      <!-- 右：礼服试穿与取件 -->
      <div class="slot-col">
        <h3 class="col-title">礼服试穿回执（衣件放行 / 晚到交接）</h3>
        <article v-for="fitting in fittings" :key="String(fitting.id)" class="fitting-card">
          <header>
            <strong>试穿单 #{{ fitting.id }} {{ fitting.礼服款式 }}</strong>
            <span class="tag" :data-state="String(fitting.返修状态)">{{ fitting.返修状态 ?? '正常' }}</span>
          </header>
          <p class="muted">
            原取件 {{ fitting.取件时间 }} ｜ 返修可取件 {{ fitting.返修可取件 ?? '—' }} ｜
            取件确认 {{ fitting.取件确认时刻 ?? '未确认' }} ｜ 取件人 {{ fitting.取件人员 || '—' }}
          </p>
          <p class="muted small">关联接妆凭单：{{ fitting.关联接妆凭单?.join('、') || '暂无' }}</p>
          <div class="fitting-actions">
            <button class="btn" type="button" @click="openRepair(fitting)">返修通知</button>
            <button class="btn primary" type="button" @click="openPickup(fitting)">取件确认放行</button>
          </div>
        </article>
      </div>
    </div>

    <!-- 换档弹窗 -->
    <div v-if="reschedule.open" class="modal-backdrop" @click.self="reschedule.open = false">
      <form class="modal" @submit.prevent="submitReschedule">
        <h3>步骤换档（仅限未开始）</h3>
        <p class="muted">步骤：{{ reschedule.step }}，签收耗时保持不变。</p>
        <label class="create-field">
          <span>计划开工</span>
          <input v-model="reschedule.start" required type="time" />
        </label>
        <label class="create-field">
          <span>计划完工（留空按原耗时顺延）</span>
          <input v-model="reschedule.end" type="time" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="reschedule.open = false">取消</button>
          <button class="btn primary" type="submit" :disabled="busy">确认换档</button>
        </div>
      </form>
    </div>

    <!-- 返修弹窗 -->
    <div v-if="repair.open" class="modal-backdrop" @click.self="repair.open = false">
      <form class="modal" @submit.prevent="submitRepair">
        <h3>裁缝返修通知</h3>
        <label class="create-field">
          <span>返修说明</span>
          <input v-model="repair.note" placeholder="如：肩部还需返修" />
        </label>
        <label class="create-field">
          <span>返修后可取件时刻</span>
          <input v-model="repair.readyAt" required type="time" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="repair.open = false">取消</button>
          <button class="btn primary" type="submit" :disabled="busy">登记返修</button>
        </div>
      </form>
    </div>

    <!-- 取件弹窗 -->
    <div v-if="pickup.open" class="modal-backdrop" @click.self="pickup.open = false">
      <form class="modal" @submit.prevent="submitPickup">
        <h3>取件确认放行礼服</h3>
        <p class="muted">试穿单 #{{ pickup.fittingId }}，工作人员按实际兑现时间放行并安排晚到交接。</p>
        <label class="create-field">
          <span>取件时刻</span>
          <input v-model="pickup.moment" required type="time" />
        </label>
        <label class="create-field">
          <span>取件人员</span>
          <input v-model="pickup.person" placeholder="如：取件员阿珍" />
        </label>
        <label class="create-field">
          <span>关联接妆凭单</span>
          <select v-model="pickup.voucherId">
            <option :value="null">沿用试穿单已关联凭单</option>
            <option v-for="voucher in vouchers" :key="String(voucher.id)" :value="Number(voucher.id)">
              {{ voucher.登记编号 }}（#{{ voucher.id }}）
            </option>
          </select>
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="pickup.open = false">取消</button>
          <button class="btn primary" type="submit" :disabled="busy">确认放行</button>
        </div>
      </form>
    </div>

    <!-- 外部预约弹窗 -->
    <div v-if="showBooking" class="modal-backdrop" @click.self="showBooking = false">
      <form class="modal" @submit.prevent="submitBooking">
        <h3>登记化妆师外部预约（计入本人占用上限）</h3>
        <label class="create-field">
          <span>化妆师</span>
          <input v-model="booking.artist" required placeholder="如：林岚" />
        </label>
        <label class="create-field">
          <span>开始时刻</span>
          <input v-model="booking.start" required type="time" />
        </label>
        <label class="create-field">
          <span>耗时（分钟）</span>
          <input v-model.number="booking.duration" required min="1" type="number" />
        </label>
        <label class="create-field">
          <span>事由</span>
          <input v-model="booking.reason" placeholder="如：另一位客人 9 点半预约" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="showBooking = false">取消</button>
          <button class="btn primary" type="submit" :disabled="busy">登记占用</button>
        </div>
      </form>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import {
  addArtistBooking,
  completeStep,
  confirmPickup,
  confirmSlots,
  getEntry,
  listEntries,
  notifyRepair,
  rescheduleStep,
  startStep,
  verifySlots,
} from '@/api/backend-service'
import type {
  FittingRow,
  MakeupStep,
  SlotReport,
  SlotReportItem,
  VoucherRow,
} from '@/data/types'

const vouchers = ref<VoucherRow[]>([])
const fittings = ref<FittingRow[]>([])
const selectedId = ref<number | null>(null)
const verifyMoment = ref('09:00')
const report = ref<SlotReport | null>(null)
const busy = ref(false)
const errorMessage = ref('')
const noticeMessage = ref('')
const showBooking = ref(false)

const reschedule = ref({ open: false, step: '', start: '', end: '' })
const repair = ref({ open: false, fittingId: 0, note: '', readyAt: '' })
const pickup = ref({ open: false, fittingId: 0, moment: '', person: '', voucherId: null as number | null })
const booking = ref({ artist: '', start: '09:30', duration: 60, reason: '' })

function flash(message: string, isError = false) {
  if (isError) errorMessage.value = message
  else noticeMessage.value = message
  window.setTimeout(() => {
    if (isError) errorMessage.value = ''
    else noticeMessage.value = ''
  }, 4000)
}

function reportBlock(stepName: string): SlotReportItem | undefined {
  return report.value?.步骤.find((item) => item.步骤 === stepName)
}

async function reload(keepSelection = true) {
  const [makeupPage, fittingPage] = await Promise.all([
    listEntries('makeup'),
    listEntries('dress_fitting'),
  ])
  vouchers.value = makeupPage.items.filter((row) => Array.isArray(row.接妆步骤)) as VoucherRow[]
  fittings.value = fittingPage.items as FittingRow[]
  if (!keepSelection || selectedId.value === null) {
    selectedId.value = vouchers.value[0] ? Number(vouchers.value[0].id) : null
  }
  if (selectedId.value !== null) {
    const fresh = await getEntry('makeup', selectedId.value)
    report.value = null
    const current = vouchers.value.find((row) => Number(row.id) === selectedId.value)
    if (current && fresh) Object.assign(current, fresh)
  }
}

function select(id: number) {
  selectedId.value = id
  report.value = null
}

async function runVerify(id: number) {
  busy.value = true
  try {
    const result = await verifySlots(id, verifyMoment.value)
    if (!result.ok || !result.entry) throw new Error(result.message)
    report.value = result.entry.report
    flash(`核验完成：可到位 ${result.entry.report.可到位步骤.length} 个步骤`)
  } catch (error) {
    flash(error instanceof Error ? error.message : '核验失败', true)
  } finally {
    busy.value = false
  }
}

async function runConfirm(id: number) {
  busy.value = true
  try {
    const result = await confirmSlots(id, verifyMoment.value)
    if (!result.ok) throw new Error(result.message)
    flash(result.message)
    await reload()
  } catch (error) {
    flash(error instanceof Error ? error.message : '确认失败', true)
  } finally {
    busy.value = false
  }
}

async function onStart(voucherId: number, step: MakeupStep) {
  busy.value = true
  try {
    const result = await startStep(voucherId, step.步骤, verifyMoment.value)
    if (!result.ok) throw new Error(result.message)
    flash(result.message)
    await reload()
  } catch (error) {
    flash(error instanceof Error ? error.message : '开工失败', true)
  } finally {
    busy.value = false
  }
}

async function onComplete(voucherId: number, step: MakeupStep) {
  busy.value = true
  try {
    const result = await completeStep(voucherId, step.步骤, verifyMoment.value)
    if (!result.ok) throw new Error(result.message)
    flash(result.message)
    await reload()
  } catch (error) {
    flash(error instanceof Error ? error.message : '完工失败', true)
  } finally {
    busy.value = false
  }
}

function openReschedule(step: MakeupStep) {
  reschedule.value = {
    open: true,
    step: step.步骤,
    start: step.计划开工 ?? '',
    end: step.计划完工 ?? '',
  }
}

async function submitReschedule() {
  if (selectedId.value === null) return
  busy.value = true
  try {
    const result = await rescheduleStep(
      selectedId.value,
      reschedule.value.step,
      reschedule.value.start,
      reschedule.value.end,
    )
    if (!result.ok) throw new Error(result.message)
    reschedule.value.open = false
    flash(result.message)
    await reload()
  } catch (error) {
    flash(error instanceof Error ? error.message : '换档失败', true)
  } finally {
    busy.value = false
  }
}

function openRepair(fitting: FittingRow) {
  repair.value = {
    open: true,
    fittingId: Number(fitting.id),
    note: '',
    readyAt: fitting.返修可取件 ?? '10:30',
  }
}

async function submitRepair() {
  busy.value = true
  try {
    const result = await notifyRepair(repair.value.fittingId, {
      返修说明: repair.value.note,
      可取件时刻: repair.value.readyAt,
    })
    if (!result.ok) throw new Error(result.message)
    repair.value.open = false
    flash(result.message)
    await reload()
  } catch (error) {
    flash(error instanceof Error ? error.message : '返修登记失败', true)
  } finally {
    busy.value = false
  }
}

function openPickup(fitting: FittingRow) {
  pickup.value = {
    open: true,
    fittingId: Number(fitting.id),
    moment: fitting.返修可取件 ?? fitting.取件时间 ?? '',
    person: '',
    voucherId: fitting.关联接妆凭单?.[0] ?? null,
  }
}

async function submitPickup() {
  busy.value = true
  try {
    const result = await confirmPickup(pickup.value.fittingId, {
      取件时刻: pickup.value.moment,
      取件人员: pickup.value.person,
      关联接妆凭单: pickup.value.voucherId,
    })
    if (!result.ok) throw new Error(result.message)
    pickup.value.open = false
    flash(result.message)
    await reload()
  } catch (error) {
    flash(error instanceof Error ? error.message : '取件确认失败', true)
  } finally {
    busy.value = false
  }
}

async function submitBooking() {
  busy.value = true
  try {
    const result = await addArtistBooking({
      化妆师: booking.value.artist,
      开始: booking.value.start,
      耗时分钟: Number(booking.value.duration),
      事由: booking.value.reason,
    })
    if (!result.ok) throw new Error(result.message)
    showBooking.value = false
    flash(result.message)
    await reload()
  } catch (error) {
    flash(error instanceof Error ? error.message : '预约登记失败', true)
  } finally {
    busy.value = false
  }
}

onMounted(() => {
  reload(false).catch((error) =>
    flash(error instanceof Error ? error.message : '接妆档位数据读取失败', true),
  )
})
</script>

<style scoped>
.slot-layout {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(280px, 1fr);
  gap: 16px;
}
.col-title {
  font-size: 15px;
  margin: 8px 0;
}
.voucher-card,
.fitting-card {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 12px;
}
.voucher-card.active {
  border-color: var(--brand);
  box-shadow: 0 0 0 1px var(--brand);
}
.voucher-head {
  cursor: pointer;
}
.voucher-head strong,
.fitting-card strong {
  margin-right: 8px;
}
.tag {
  display: inline-block;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 999px;
  background: #e6ede7;
  color: #344e40;
}
.tag[data-state='返修中'] {
  background: #fde8d6;
  color: #9a5b17;
}
.tag[data-state='已取件'] {
  background: #dcefe0;
  color: #1d6b35;
}
.tag[data-state='已完成'] {
  background: #dcefe0;
  color: #1d6b35;
}
.muted {
  color: var(--muted);
  font-size: 12px;
}
.small {
  font-size: 11px;
}
.verify-bar {
  display: flex;
  gap: 10px;
  align-items: flex-end;
  margin: 10px 0;
  flex-wrap: wrap;
}
.verify-bar label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: var(--muted);
}
.verify-bar input {
  padding: 7px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
}
.chip-row {
  list-style: none;
  padding: 0;
  margin: 8px 0;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.chip {
  font-size: 12px;
  border-radius: 999px;
  padding: 4px 10px;
}
.chip.ok {
  background: #dcefe0;
  color: #1d6b35;
}
.chip.info {
  background: #e2ecfb;
  color: #1d4f91;
}
.chip.warn {
  background: #fde8d6;
  color: #9a5b17;
}
.chip.neutral {
  background: #eef1ef;
  color: #42544b;
}
.step-table {
  margin-top: 8px;
}
.flag {
  display: inline-block;
  font-size: 11px;
  border-radius: 4px;
  padding: 1px 6px;
  margin-left: 4px;
}
.flag.dress {
  background: #fde8d6;
  color: #9a5b17;
}
.flag.solo {
  background: #e2ecfb;
  color: #1d4f91;
}
.flag.self {
  background: #f3e3fb;
  color: #7a2e96;
}
.cond {
  font-size: 12px;
}
.cond.dress {
  color: #9a5b17;
}
.cond.ok {
  color: #1d6b35;
}
.cond.blocked,
.blocked {
  color: #b42318;
}
.fitting-actions {
  display: flex;
  gap: 8px;
  margin-top: 8px;
}
.notice-text {
  color: #1d6b35;
  background: #dcefe0;
  border-radius: 6px;
  padding: 8px 12px;
  font-size: 13px;
}
.modal select {
  width: 100%;
  padding: 8px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
}
@media (max-width: 980px) {
  .slot-layout {
    grid-template-columns: 1fr;
  }
}
</style>
