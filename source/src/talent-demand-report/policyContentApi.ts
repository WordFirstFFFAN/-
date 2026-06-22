const defaultPolicyContentBaseUrl = import.meta.env.DEV ? 'http://127.0.0.1:8765' : '';
const macroBackgroundPath = '/api/macro-background';
const surveyPurposePath = '/api/survey-purpose';
const industryChainPath = '/api/industry-chain';
const sampleDistributionPath = '/api/sample-distribution';
const sampleSituationPath = '/api/sample-situation-analysis';
const sampleSituationFallbackPaths = ['/api/sample-situation'];
const regionalIndustryMapPath = '/api/regional-industry-map';
const regionalPolicyBackgroundPath = '/api/regional-policy-background';
const talentDemandMapPath = '/api/talent-demand-map';
const policyStorePath = '/api/policy-store';
const difyApplicationFieldsPath = '/api/dify/application-fields';
const difyApplicationFieldPath = '/api/dify/application-field';
const difySectionsPath = '/api/dify/sections';
const difySectionPath = '/api/dify/section';

function trimTrailingSlash(value: string) {
    return value.replace(/\/+$/, '');
}

export function getPolicyContentBaseUrl() {
    const explicitBaseUrl = import.meta.env.VITE_POLICY_CONTENT_BASE_URL;
    if (explicitBaseUrl) return trimTrailingSlash(explicitBaseUrl);

    const legacyEndpoint = import.meta.env.VITE_POLICY_CONTENT_ENDPOINT;
    if (legacyEndpoint) {
        return trimTrailingSlash(legacyEndpoint).replace(/\/api\/macro-background$/, '');
    }

    return defaultPolicyContentBaseUrl;
}

export function getMacroBackgroundEndpoint() {
    const explicitEndpoint = import.meta.env.VITE_POLICY_MACRO_BACKGROUND_ENDPOINT;
    if (explicitEndpoint) return trimTrailingSlash(explicitEndpoint);

    const legacyEndpoint = import.meta.env.VITE_POLICY_CONTENT_ENDPOINT;
    if (legacyEndpoint && /\/api\/macro-background\/?$/.test(legacyEndpoint)) {
        return trimTrailingSlash(legacyEndpoint);
    }

    return `${getPolicyContentBaseUrl()}${macroBackgroundPath}`;
}

export function getMacroBackgroundStreamEndpoint() {
    return `${getPolicyContentBaseUrl()}${macroBackgroundPath}/stream`;
}

export function getSurveyPurposeEndpoint() {
    const explicitEndpoint = import.meta.env.VITE_SURVEY_PURPOSE_ENDPOINT;
    if (explicitEndpoint) return trimTrailingSlash(explicitEndpoint);

    return `${getPolicyContentBaseUrl()}${surveyPurposePath}`;
}

export function getIndustryChainEndpoint() {
    return `${getPolicyContentBaseUrl()}${industryChainPath}`;
}

export function getSampleDistributionEndpoint() {
    return `${getPolicyContentBaseUrl()}${sampleDistributionPath}`;
}

export function getSampleSituationEndpoint() {
    const explicitEndpoint = import.meta.env.VITE_SAMPLE_SITUATION_ENDPOINT;
    if (explicitEndpoint) return trimTrailingSlash(explicitEndpoint);

    return `${getPolicyContentBaseUrl()}${sampleSituationPath}`;
}

export function getSampleSituationEndpoints() {
    const explicitEndpoint = import.meta.env.VITE_SAMPLE_SITUATION_ENDPOINT;
    if (explicitEndpoint) return [trimTrailingSlash(explicitEndpoint)];

    return Array.from(new Set([
        `${getPolicyContentBaseUrl()}${sampleSituationPath}`,
        ...sampleSituationFallbackPaths.map(path => `${getPolicyContentBaseUrl()}${path}`)
    ]));
}

export function getRegionalIndustryMapEndpoint() {
    return `${getPolicyContentBaseUrl()}${regionalIndustryMapPath}`;
}

export function getRegionalPolicyBackgroundEndpoint() {
    return `${getPolicyContentBaseUrl()}${regionalPolicyBackgroundPath}`;
}

export function getTalentDemandMapEndpoint() {
    return `${getPolicyContentBaseUrl()}${talentDemandMapPath}`;
}

export function getPolicyStoreEndpoint() {
    return `${getPolicyContentBaseUrl()}${policyStorePath}`;
}

export function getDifyApplicationFieldsEndpoint(): string {
    return `${getPolicyContentBaseUrl()}${difyApplicationFieldsPath}`;
}

export function getDifyApplicationFieldEndpoint(field: string, refresh = false): string {
    const params = new URLSearchParams({ query: field });
    if (refresh) params.set('refresh', '1');
    return `${getPolicyContentBaseUrl()}${difyApplicationFieldPath}?${params.toString()}`;
}

export function getDifySectionsEndpoint(): string {
    return `${getPolicyContentBaseUrl()}${difySectionsPath}`;
}

export function getDifySectionEndpoint(id: string, refresh = false): string {
    const params = new URLSearchParams({ id });
    if (refresh) params.set('refresh', '1');
    return `${getPolicyContentBaseUrl()}${difySectionPath}?${params.toString()}`;
}
