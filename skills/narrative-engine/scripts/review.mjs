// Pure review rules shared by story replay and the skill adapter.
function metrics(rows, definitions, blockers) {
  const results = new Map()
  const visiting = new Set()
  function compute(id) {
    if (results.has(id)) return results.get(id)
    if (visiting.has(id)) throw Error('metric cycle at ' + id)
    if (!Object.hasOwn(definitions, id)) throw Error('missing metric ' + id)
    const spec = definitions[id]
    visiting.add(id)
    try {
      const { operation, terms, unit, precision = 0 } = spec
      if (!unit || !Number.isInteger(precision) || precision < 0 || precision > 8)
        throw Error('invalid unit or precision')
      if (!['sum','difference','ratio'].includes(operation) || !Array.isArray(terms) ||
          !terms.length || (operation !== 'sum' && terms.length !== 2))
        throw Error('invalid operation or arity')
      const inputs = terms.map(term => {
        if (term.metric) return compute(term.metric)
        const row = rows.get(term.scene)
        const value = row?.applied ? row.writes[term.key] : undefined
        if (!Number.isFinite(value)) throw Error('unknown input ' + term.scene + '/' + term.key)
        return { value, unit: term.unit }
      })
      const inputUnit = inputs[0].unit
      if (!inputUnit || inputs.some(x => x.unit !== inputUnit) ||
          unit !== (operation === 'ratio' ? 'ratio' : inputUnit)) throw Error('unit mismatch')
      const values = inputs.map(x => x.value)
      let value = values.reduce((a,b) => a + b)
      if (operation === 'difference') value = values[0] - values[1]
      if (operation === 'ratio') {
        if (!values[1]) throw Error('zero denominator')
        value = values[0] / values[1]
      }
      if (!Number.isFinite(value) || Math.abs(value) > Number.MAX_SAFE_INTEGER)
        throw Error('out of range')
      value = Number(value.toFixed(precision))
      if (spec.value != null && spec.value !== value) blockers.push(id + ' expected ' + value + ' ' + unit)
      results.set(id, {value, unit})
      return results.get(id)
    } finally {
      visiting.delete(id)
    }
  }
  for (const id of Object.keys(definitions)) {
    try { compute(id) }
    catch (error) { blockers.push(id + ' ' + error.message) }
  }
  return Object.fromEntries(results)
}

function links(rows, edges) {
  const candidates = []
  const calls = new Map()
  for (const row of rows) {
    const text = row.text || ''
    const missed = text.match(/(?:전화를 받지 않|전화를 받지 않았|부재중 전화가 왔|전화를 걸었[^.\n]{0,80}신호음|missed a call|call went unanswered)/i)
    const recalled = text.match(/(?:부재중 전화[^.\n]{0,40}(?:떠올|생각|기억)|전화했을 때 울리던 신호음|remembered the missed call)/i)
    const participants = row.actors || []
    if (recalled) {
      const matches = [...new Set(participants.flatMap(actor => calls.get(actor) || []))]
      for (const source of matches) {
        if (edges.some(e => e.from === source.id && e.to === row.id &&
            e.status !== 'rejected' && ['RECALLS','REVEALS'].includes(e.kind.toUpperCase()))) continue
        candidates.push({from:source.id, to:row.id, kind:'RECALLS', status:'proposed',
          evidence:[source.quote, recalled[0]], reason:'Shared participant and explicit call recollection'})
      }
    }
    if (missed) {
      const source = {id:row.id, quote:missed[0]}
      for (const actor of participants) calls.set(actor, [...(calls.get(actor) || []),source])
    }
  }
  return candidates
}

function commitments(rows, blockers) {
  const open = new Map()
  const warnings = []
  for (const row of rows) {
    if (!row.applied) continue
    for (const entry of row.commitments || []) {
      const {id, status, quote} = entry
      const prior = open.get(id)
      if (!id || !quote || !row.text?.includes(quote)) {
        blockers.push(row.id + ' missing commitment evidence')
        continue
      }
      if (['offered','promised','care'].includes(status)) {
        if (prior || !entry.actor || !entry.recipient || !entry.goal)
          blockers.push(row.id + ' invalid opening ' + id)
        else open.set(id,{...entry, scene:row.id})
      } else if (!prior) blockers.push(row.id + ' missing opening ' + id)
      else if (status === 'accepted' && prior.status === 'offered') prior.status = 'promised'
      else if (['fulfilled','declined','interrupted'].includes(status) ||
               (status === 'deferred' && entry.reason)) open.delete(id)
      else blockers.push(row.id + ' invalid transition ' + id)
    }
    for (const [id, item] of open) {
      if (row.exits?.includes(item.actor) || row.exits?.includes(item.recipient)) {
        warnings.push({id, start:item.scene, end:row.id, status:item.status, reason:'Unexplained exit'})
        open.delete(id)
      }
    }
  }
  for (const [id,item] of open)
    warnings.push({id, start:item.scene, status:item.status, reason:'Unresolved at end'})
  return warnings
}

function evidence(row, observation, blockers) {
  for (const [key,value] of Object.entries(observation.facts || {})) {
    const quote = observation.quotes?.[key]
    if (!quote || !row.text?.includes(quote)) {
      blockers.push(row.id + ' missing evidence ' + key)
      continue
    }
    if (typeof value === 'number') {
      const numbers = quote.match(/[-+]?\d+(?:,\d{3})*(?:\.\d+)?/g) || []
      if (!numbers.some(n => Number(n.replaceAll(',','')) === value))
        blockers.push(row.id + ' unsupported number ' + key)
    }
    const detail = observation.details?.[key]
    const expected = row.evidenceRules?.[key]
    if (expected) {
      for (const field of ['speaker','subject','predicate','unit','modality']) {
        if (expected[field] != null && expected[field] !== detail?.[field])
          blockers.push(row.id + ' mismatched ' + field + ' ' + key)
      }
      if (expected.unit && !quote.includes(expected.unit))
        blockers.push(row.id + ' missing unit ' + key)
    }
    if ((value === 'confirmed' || expected?.modality === 'confirmed') &&
        /(?:것 같|지도 모르|아마|might|perhaps|suspect)/i.test(quote))
      blockers.push(row.id + ' uncertain evidence ' + key)
  }
}

export function review({rows, edges = [], definitions = {}, observations = {}, directives = {}}) {
  const blockers = []
  const byId = new Map(rows.map(row => [row.id,row]))
  for (const [id,d] of Object.entries(directives)) {
    if (d.value?.cast && d.value?.scenes) blockers.push(id + ' embedded adaptation')
  }
  for (const [id,obs] of Object.entries(observations)) {
    if (!byId.has(id)) blockers.push('unknown observation ' + id)
    else evidence(byId.get(id),obs,blockers)
  }
  const computed = metrics(byId,definitions,blockers)
  const candidates = links(rows,edges)
  const obligations = commitments(rows,blockers)
  return {computed,candidates,obligations,blockers:[...new Set(blockers)].sort()}
}

export function coverage({pending, selected, validated, blockers, approved}) {
  const remaining = new Set(pending)
  const checked = new Set(validated)
  if (approved && !blockers.length && selected.every(id => checked.has(id)))
    for (const id of selected) remaining.delete(id)
  return [...remaining].sort()
}

export function repairDecision({base, current, selected, locked, failures, history = [], limit = 2}) {
  const issues = [...new Set(failures.map(f => JSON.stringify([f.id,f.reason])))].sort()
  if (base !== current) return 'stale'
  if (failures.some(f => locked.includes(f.id))) return 'locked'
  if (failures.some(f => !selected.includes(f.id) || f.planChange)) return 'review-plan'
  if (!issues.length) return 'ready'
  if (history.length >= limit || history.some(entry => JSON.stringify(entry) === JSON.stringify(issues)))
    return 'stop'
  return {retry:[...new Set(failures.map(f => f.id))], signature:issues}
}
