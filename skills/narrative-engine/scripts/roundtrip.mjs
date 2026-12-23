// Keep references on the evaluator side. Send only the generated packet to a fresh writer.
import { readFileSync, writeFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'

const chars = text => [...text.normalize('NFC')]
const count = text => chars(text).length
const round = x => Number(x.toFixed(4))
function histogram(items, classify) {
  const frequencies = {}
  for (const item of items) {
    const category = classify(item)
    frequencies[category] = (frequencies[category] || 0) + 1
  }
  return Object.fromEntries(Object.entries(frequencies).map(([k,v])=>[k,round(v/items.length)]))
}

export function style(text) {
  if (!text?.trim()) throw Error('Missing manuscript')
  const lines = text.trim().split(/\r?\n/).filter(s=>s.trim())
  const sentences = text.split(/(?<=[.!?。！？…])(?:[”’"])?\s+|\n+/u).filter(s=>s.trim())
  const lengths = sentences.map(s=>count(s.trim()))
  const surface = text.normalize('NFC')
  const quotes = surface.match(/“[^”]*”|"[^"]*"/gu) || []
  const endings = sentences.map(s=>s.replace(/[.!?。！？…“”"'’\s]+$/gu,''))
  const size = count(surface)
  return {
    characters:size, paragraphs:lines.length, sentences:sentences.length,
    meanSentence:round(lengths.reduce((a,b)=>a+b,0)/lengths.length),
    sentenceLengths:histogram(lengths,n=>n<=15?'short':n<=45?'medium':n<=90?'long':'extended'),
    endings:histogram(endings,s=>s.match(/(?:하였다|하였더라|했다|이었다|였다|었다|았다|더라|니다|어요|아요|요|다|냐|지|네|오)$/u)?.[0] || 'other'),
    quotedShare:round(quotes.reduce((a,q)=>a+count(q),0)/size),
    punctuationPer1000:Object.fromEntries([',','!','?','…','—'].map(p=>[p,round(1000*(surface.split(p).length-1)/size)]))
  }
}

function grams(text,n) {
  const symbols = chars(text.replace(/\s+/gu,' ').trim())
  const result = new Map()
  for (let i=0;i+n<=symbols.length;i++) {
    const key = symbols.slice(i,i+n).join('')
    result.set(key,(result.get(key)||0)+1)
  }
  return result
}

function overlap(left,right,n) {
  const a = grams(left,n), b = grams(right,n)
  let common = 0, total = 0
  for (const [key,value] of a) {
    total += value
    common += Math.min(value,b.get(key)||0)
  }
  for (const value of b.values()) total += value
  return total ? round(2*common/total) : null
}

export function prepare(reference, plan) {
  const seen = new Set()
  const scenes = plan.scenes.map(({id,beats,voice=[]})=>{
    if (!/^[A-Za-z0-9_.-]{1,48}$/.test(id) || seen.has(id)) throw Error('Invalid scene ID')
    seen.add(id)
    if (!Object.hasOwn(reference,id) || !Array.isArray(beats) || !beats.length)
      throw Error('Missing reference or beats '+id)
    return {id,beats,voice,style:style(reference[id])}
  })
  if (!scenes.length || seen.size !== Object.keys(reference).length) throw Error('Incomplete scene coverage')
  const source = scenes.map(s=>reference[s.id]).join('\n\n')
  const fingerprints = grams(source,24)
  for (const items of [plan.voice,...scenes.flatMap(s=>[s.beats,s.voice])]) {
    if (!Array.isArray(items)) throw Error('Expected an array of descriptions')
    for (const item of items) {
      if (typeof item !== 'string' || !item.trim() || count(item)>160) throw Error('Invalid descriptor')
      for (const phrase of grams(item,24).keys())
        if (fingerprints.has(phrase)) throw Error('Source passage in writer packet')
    }
  }
  return {version:'roundtrip-1',voice:plan.voice,style:style(source),scenes}
}

export function compare(reference,draft) {
  const ids = Object.keys(reference)
  if (!ids.length || ids.length !== Object.keys(draft).length ||
      ids.some(id=>!Object.hasOwn(draft,id))) throw Error('Scene coverage mismatch')
  const evaluate = (a,b)=>{
    const original = style(a), generated = style(b)
    return {original,generated,exact:a===b,characterTrigramF1:overlap(a,b,3),
      lengthRatio:round(generated.characters/original.characters),
      dialogueGap:round(generated.quotedShare-original.quotedShare),
      meanSentenceGap:round(generated.meanSentence-original.meanSentence)}
  }
  return {overall:evaluate(ids.map(id=>reference[id]).join('\n\n'),ids.map(id=>draft[id]).join('\n\n')),
    scenes:Object.fromEntries(ids.map(id=>[id,evaluate(reference[id],draft[id])]))}
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [, ,action,reference,input,output] = process.argv
  if (!['prepare','compare'].includes(action) || !output)
    throw Error('Use prepare reference.json plan.json packet.json or compare reference.json draft.json report.json')
  const read = path => JSON.parse(readFileSync(path,'utf8'))
  const run = action === 'prepare' ? prepare : compare
  writeFileSync(output,JSON.stringify(run(read(reference),read(input)),null,2)+'\n',{flag:'wx'})
}
