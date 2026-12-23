import {readFileSync,appendFileSync} from 'node:fs'
import {valid,ensure} from './core.mjs'
const s=valid(JSON.parse(readFileSync(process.argv[2],'utf8')))
const count=Object.values(s.events).flat().length
ensure(s.upcoming.some(row=>Date.parse(row[2])>Date.now()),'No future dates available')
const msg='Verified '+count+' releases in '+Object.keys(s.events).length+' categories. Data as of '+s.asof+' ET.'
console.log(msg)
if(process.env.GITHUB_STEP_SUMMARY)appendFileSync(process.env.GITHUB_STEP_SUMMARY,msg+'\n')
