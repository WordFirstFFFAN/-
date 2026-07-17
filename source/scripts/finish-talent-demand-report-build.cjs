const fs = require('node:fs')
const path = require('node:path')
const zlib = require('node:zlib')

const outDir = path.resolve(__dirname, '..', '..', 'dist', 'dist-talent-demand-report')
const source = path.join(outDir, 'talent-demand-report.html')
const target = path.join(outDir, 'index.html')
const assetsDir = path.join(outDir, 'assets')

if (!fs.existsSync(source)) {
    throw new Error(`Missing standalone entry: ${source}`)
}

function listAsset(pattern) {
    if (!fs.existsSync(assetsDir)) return []
    return fs.readdirSync(assetsDir)
        .filter(name => pattern.test(name))
        .sort()
}

function injectReportPreloads(html) {
    const assetBase = html.match(/src="([^"]*\/?assets\/)[^"]+\.js"/)?.[1] || '/assets/'
    const reportJs = listAsset(/^talent_demand_report-[\w-]+\.js$/)[0]
    const reportCss = listAsset(/^talent_demand_report-[\w-]+\.css$/)[0]
    const reportTaskStoreJs = listAsset(/^reportTaskStore-[\w-]+\.js$/)[0]
    const preloadItems = [
        reportJs && { rel: 'modulepreload', href: `${assetBase}${reportJs}` },
        reportTaskStoreJs && { rel: 'modulepreload', href: `${assetBase}${reportTaskStoreJs}` },
        reportCss && { rel: 'stylesheet', href: `${assetBase}${reportCss}` }
    ].filter(Boolean)
    if (!preloadItems.length || html.includes('talent-report-route-preload')) return html
    const script = [
        '<script id="talent-report-route-preload">',
        '(function(){',
        'var isReport=/\\/admin\\/drone_data_platform_talent_demand_report/.test(location.pathname);',
        'if(!isReport)return;',
        `var assets=${JSON.stringify(preloadItems)};`,
        'assets.forEach(function(asset){',
        'var link=document.createElement("link");',
        'link.rel=asset.rel;',
        'link.href=asset.href;',
        'if(asset.rel==="modulepreload")link.crossOrigin="";',
        'document.head.appendChild(link);',
        '});',
        '})();',
        '</script>'
    ].join('')
    return html.replace('</head>', `    ${script}\n  </head>`)
}

function compressFile(filePath) {
    const sourceBuffer = fs.readFileSync(filePath)
    fs.writeFileSync(`${filePath}.gz`, zlib.gzipSync(sourceBuffer, { level: 9 }))
    if (typeof zlib.brotliCompressSync === 'function') {
        fs.writeFileSync(
            `${filePath}.br`,
            zlib.brotliCompressSync(sourceBuffer, {
                params: {
                    [zlib.constants.BROTLI_PARAM_QUALITY]: 11
                }
            })
        )
    }
}

function compressStaticAssets() {
    const compressibleExtensions = new Set(['.html', '.js', '.css', '.json', '.svg', '.txt', '.ttf'])
    const files = [
        source,
        target,
        ...fs.existsSync(assetsDir)
            ? fs.readdirSync(assetsDir).map(name => path.join(assetsDir, name))
            : []
    ]
    files.forEach(filePath => {
        if (!fs.existsSync(filePath) || !fs.statSync(filePath).isFile()) return
        if (filePath.endsWith('.gz') || filePath.endsWith('.br')) return
        if (!compressibleExtensions.has(path.extname(filePath))) return
        compressFile(filePath)
    })
}

const html = injectReportPreloads(fs.readFileSync(source, 'utf8'))
fs.writeFileSync(source, html)
fs.copyFileSync(source, target)
compressStaticAssets()
