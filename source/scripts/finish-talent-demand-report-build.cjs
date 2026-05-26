const fs = require('node:fs')
const path = require('node:path')

const outDir = path.resolve(__dirname, '..', '..', 'dist', 'dist-talent-demand-report')
const source = path.join(outDir, 'talent-demand-report.html')
const target = path.join(outDir, 'index.html')

if (!fs.existsSync(source)) {
    throw new Error(`Missing standalone entry: ${source}`)
}

fs.copyFileSync(source, target)
