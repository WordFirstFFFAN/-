import { getPolicyContentBaseUrl } from '@/talent-demand-report/policyContentApi'

export interface ClawMajorSelectRow {
    id: number
    title: string
    code?: string
    grade?: string
    type?: string
}

interface SchoolMajorMapResponse {
    success?: boolean
    majors?: Array<{
        id?: number | string
        title?: string
        code?: string
        level?: string
        grade?: string
    }>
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

export async function clawMajorSelect(params: { limit?: number; schoolLevel?: string } = {}): Promise<{ data: ClawMajorSelectRow[] }> {
    const response = await fetch(apiUrl('/api/school-major-map', {
        school_level: params.schoolLevel
    }))
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const payload = (await response.json()) as SchoolMajorMapResponse
    if (payload.success === false) throw new Error(payload.error || '专业列表查询失败')
    const rows = (payload.majors || [])
        .map(item => ({
            id: Math.max(0, Number(item.id) || 0),
            title: String(item.title || '').trim(),
            code: String(item.code || '').trim(),
            grade: String(item.grade || item.level || '').trim()
        }))
        .filter(item => item.id > 0 && item.title)
    return { data: rows.slice(0, Math.max(1, Number(params.limit) || rows.length)) }
}
