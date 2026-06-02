import { getPolicyContentBaseUrl } from '@/talent-demand-report/policyContentApi'

export interface ClawSchoolRow {
    id: number
    title: string
    code?: string
    province?: string
    city?: string
    county?: string
}

export interface ClawSchoolProvinceStat {
    province: string
    count: number
}

export interface ClawSchoolCompareHistoryRow {
    id: number
    compare: string
    compare_school?: string
    create_time?: number
    update_time?: number
}

export interface ClawSchoolManageRow extends ClawSchoolRow {
    college?: string
    establish_date?: string
    is_double_high?: string
    is_military_oriented?: string
    enrollment_scale?: string
    enrollment_trend?: string
    admission_score?: string
    provincial_control_line?: string
    student_quality?: string
    full_time_teachers?: string
    senior_title_count?: string
    double_qualified_ratio?: string
    leading_talent?: string
    enterprise_part_time_count?: string
    teaching_competition_awards?: string
    has_teaching_innovation_team?: string
    training_objective?: string
    courses?: string
    premium_courses?: string
    planning_textbooks?: string
    resource_database?: string
    training_conditions?: string
    teaching_achievement_awards?: string
    has_industry_college?: string
    has_two_integration?: string
    has_apprenticeship?: string
    internationalization?: string
    total_graduates?: string
    vocational_training?: string
    skill_competition_awards?: string
    employment_direction?: string
    employment_status?: string
    further_education?: string
    research_projects?: string
    social_service?: string
    standard_setting?: string
    paper_count?: string
    patent_count?: string
    major_info?: Array<{ major_name: string; major_code: string; major_category: string }>
    [key: string]: unknown
}

interface ApiResponse<T> {
    ok?: boolean
    success?: boolean
    data?: T
    error?: string
}

function apiUrl(path: string, params: Record<string, string | number | undefined> = {}): string {
    const url = new URL(`${getPolicyContentBaseUrl()}${path}`, window.location.origin)
    Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== '') url.searchParams.set(key, String(value))
    })
    url.searchParams.set('t', String(Date.now()))
    return url.toString()
}

async function getJson<T>(path: string, params: Record<string, string | number | undefined> = {}): Promise<T> {
    const response = await fetch(apiUrl(path, params))
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const payload = (await response.json()) as ApiResponse<T>
    if (payload.ok === false || payload.success === false) throw new Error(payload.error || '接口查询失败')
    return payload.data as T
}

export async function clawSchoolDistribution(params: {
    major_id?: number
    page?: number
    limit?: number
    province?: string
}): Promise<{ data: { list: ClawSchoolRow[]; province_stats: ClawSchoolProvinceStat[] } }> {
    const data = await getJson<{ list: ClawSchoolRow[]; province_stats: ClawSchoolProvinceStat[] }>('/api/claw/school-distribution', {
        major_id: params.major_id || 0,
        province: params.province || '',
        limit: params.limit || 10000
    })
    return { data: { list: Array.isArray(data?.list) ? data.list : [], province_stats: Array.isArray(data?.province_stats) ? data.province_stats : [] } }
}

export async function clawSchoolCompare(ids: number[], historyId?: number, majorId?: number): Promise<{ data: ClawSchoolManageRow[] }> {
    const data = await getJson<ClawSchoolManageRow[]>('/api/claw/school-compare', {
        ids: ids.join(','),
        history_id: historyId || '',
        major_id: majorId || 0
    })
    return { data: Array.isArray(data) ? data : [] }
}

const historyMemory = new Map<number, ClawSchoolCompareHistoryRow[]>()
let nextHistoryId = 1

export async function clawSchoolCompareHistoryList(params: { major_id?: number }): Promise<{ data: ClawSchoolCompareHistoryRow[] }> {
    const majorId = Number(params.major_id || 0)
    return { data: [...(historyMemory.get(majorId) || [])] }
}

export async function clawSchoolCompareHistorySave(ids: number[], majorId?: number): Promise<{ data: ClawSchoolCompareHistoryRow }> {
    const mid = Number(majorId || 0)
    const now = Math.floor(Date.now() / 1000)
    const row: ClawSchoolCompareHistoryRow = {
        id: nextHistoryId++,
        compare: ids.join(','),
        compare_school: ids.join('、'),
        create_time: now,
        update_time: now
    }
    const rows = [row, ...(historyMemory.get(mid) || [])].slice(0, 20)
    historyMemory.set(mid, rows)
    return { data: row }
}
