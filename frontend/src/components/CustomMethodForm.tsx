/**
 * "Add a method": a method typed by hand, in the Methods tab.
 *
 * What is typed here is the user's own statement. It is labelled "user-entered" and
 * "not reviewed" wherever it appears, it is private until the author says otherwise,
 * and sharing it with all users needs a consent to the contribution licence.
 * The server checks everything again; this form only helps the author get it right.
 */
import axios from 'axios'
import { useEffect, useId, useState } from 'react'
import { STUDY_TYPES, studyTypeLabel } from './studyTypes'
import { apiError } from '../session'
import {
  CONTRIBUTION_LICENCE, DETAIL_FIELDS, DOMAIN_MATCH_OPTIONS, PERFORMANCE_BASIS_OPTIONS,
  SOURCE_KIND_OPTIONS, VALIDATION_OPTIONS, VISIBILITY_LABEL,
  type MethodRow,
} from './methodsData'
import {
  BASIS_LABEL, SCALE_LABEL, UNIT_ROWS, useUnits, type UnitCatalogue, type UnitKey,
} from './unitsData'

const MUTED = '#6b7178'
const control: React.CSSProperties = {
  fontSize: 13, padding: '7px 9px', borderRadius: 8, border: '1px solid #c9ccc6',
  background: 'white', boxSizing: 'border-box', width: '100%',
}
const button: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}

interface Project { id: string; name: string; rights?: string }
interface KeRow { ke_id: string; title: string; level: string }
interface WikiHit { guid: string; aop_wiki_id: string | null; title: string; biological_organization_level?: string | null }

const HELP = {
  title: 'A short name people will recognise. Example: "Estradiol ELISA in cell medium".',
  description: 'What the method does and how, in a few sentences. Example: "Competitive ELISA that reads estradiol released by MCF-7 cells after 24 h."',
  principle: 'The physical or biochemical idea behind the read-out. Example: "Competitive immunoassay with colorimetric detection".',
  analyte: 'The thing that is measured. Example: "17-beta-estradiol".',
  matrix: 'What the sample is made of. Example: "Cell culture medium", "Rat serum".',
  system: 'The species, cell line or tissue tested. Example: "MCF-7 cells", "Zebrafish embryo, 96 hpf".',
  studyType: 'The kind of study the method is used in. Example: "In vitro" for a cell-based assay, "In vivo" for a test in a living animal. Leave empty when it is not stated.',
  lod: 'The lowest amount the method can reliably detect, as a number. Pick its unit beside it. Example: 0.5, with ng/mL as the unit.',
  loq: 'The lowest amount the method can measure with acceptable accuracy, as a number. Pick its unit beside it. Example: 1.5, with ng/mL as the unit.',
  uloq: 'The highest amount the method measures with acceptable accuracy. Above it the signal saturates. Example: 80, with ng/mL as the unit.',
  range: 'The working or dynamic range, as text. Example: "1.5 to 80". Pick its unit beside it.',
  unit: 'Pick from the list so that results from different papers can be compared; each unit is stored as a UCUM code with its Units of Measurement Ontology id. A unit that is not listed can be typed as free text and is flagged as such. No value is ever converted.',
  readoutUnit: 'The unit the read-out is reported in. Example: "RLU" for luminescence, "fold" for a ratio to the control.',
  scale: 'The kind of number the read-out is. Ratio has a true zero (a concentration); interval has none (a temperature); ordinal is a rank; count is a number of events; binary is yes or no; nominal is a category; censored is "below or above a limit".',
  readoutBasis: 'Whether the read-out is an absolute value or is relative to something, and to what. Example: relative to a control, with the note "fold of vehicle".',
  controls: 'The controls the method itself requires, as its protocol or guideline states them. Example: "A positive control and a vehicle control on every plate". Not the controls one experiment used.',
  perfBasis: 'How this figure was obtained: determined in the source you cite, cited there from another source, or stated by the manufacturer (a kit insert). Leave empty if you do not know.',
  detail: 'Typed as the source states it. Leave empty when the source does not say.',
  domainMatch: 'Whether the taxon the method was shown in matches the key event\'s taxonomic applicability. Pick Unknown when you cannot tell; leave empty if you have not checked.',
  validation: 'How far the method has been validated. OECD test guideline and ISO or CEN standard are formal standards; "Validated, not a test guideline" passed a formal validation study; "Published method" is described in a paper; "Used in one laboratory only" has no outside check.',
  sourceKind: 'Where the method comes from: a publication, your own SOP, a vendor protocol, something else (then describe it in Basis), or none stated.',
  doi: 'The DOI of the paper, if there is one. Example: 10.1016/j.tiv.2020.104912.',
  link: 'A web address for the protocol or the vendor page. It must start with https://.',
  basis: 'The SOP number or the vendor protocol name. Example: "SOP-ELISA-012, version 3".',
  sop: 'Where the written protocol is. A protocols.io DOI (10.17504/protocols.io.xxxx), a DB-ALM protocol number (DB-ALM 115), a web link, or an RRID with its prefix (RRID:SCR_001905). Only the DOI and RRID forms are checked for their shape; anything else is kept as typed. Leave empty when there is none.',
  kes: 'The key events the method measures. Pick from your projects\' key events, or look up any AOP-Wiki key event, even one nobody has assessed yet. Only key events that exist in AOP-Wiki or in Ponder are accepted.',
  lookup: 'Type three or more characters of a key event title. Example: "aromatase inhibition". Only the id, title and level are kept from AOP-Wiki.',
  visibility: 'Only me: nobody else sees it. Share with projects: members of the projects you tick, from the projects you belong to. All users: every approved user of Ponder, which needs your consent to the licence.',
}

type Visibility = 'private' | 'projects' | 'platform'

/** A small "?" that explains a field. Opens on hover and on keyboard focus. */
function Help({ topic, text }: { topic: string; text: string }) {
  const [open, setOpen] = useState(false)
  const tipId = useId()
  return (
    <span style={{ position: 'relative', display: 'inline-block', marginLeft: 5 }}>
      <span role="button" tabIndex={0} aria-label={`Help: ${topic}`} aria-describedby={open ? tipId : undefined}
            onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}
            onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
            onKeyDown={(e) => { if (e.key === 'Escape') setOpen(false) }}
            style={{ display: 'inline-flex', alignItems: 'center', justifyContent: 'center', width: 15,
                     height: 15, borderRadius: '50%', border: '1px solid #9aa0a6', color: MUTED,
                     fontSize: 10.5, fontWeight: 700, cursor: 'help', background: 'white' }}>?</span>
      {open && (
        <span id={tipId} role="tooltip"
              style={{ position: 'absolute', zIndex: 20, left: 0, top: 19, width: 260, padding: '6px 9px',
                       background: '#2b3136', color: 'white', borderRadius: 6, fontSize: 12, lineHeight: 1.45,
                       fontWeight: 400, boxShadow: '0 2px 8px rgba(0,0,0,.2)' }}>{text}</span>
      )}
    </span>
  )
}

/** A red asterisk: this field is needed before the method counts as complete. */
function Required() {
  return <span aria-label="required"
               style={{ color: '#c0392b', marginLeft: 3, fontWeight: 700 }}>*</span>
}

/** The fields a method needs before it can be shared; the server applies the same rule. */
export function missingRequired(f: { title: string; measurement_principle: string
  source_kind: string; source_doi: string; source_url: string; source_basis: string }, keCount: number): string[] {
  const out: string[] = []
  if (!f.title.trim()) out.push('name')
  if (keCount < 1) out.push('key event')
  if (!f.measurement_principle.trim()) out.push('measurement principle')
  const kind = f.source_kind
  if (!kind || (kind === 'other' && !f.source_basis.trim())
      || (kind !== 'none' && !(f.source_doi.trim() || f.source_url.trim() || f.source_basis.trim()))) {
    out.push('source')
  }
  return out
}

function Labelled({ label, hint, help, required, children }: {
  label: string; hint?: string; help?: string; required?: boolean
  children: (id: string) => React.ReactNode
}) {
  const id = useId()
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 3, flex: '1 1 220px', minWidth: 0 }}>
      <span>
        <label htmlFor={id} style={{ fontSize: 12, color: MUTED, fontWeight: 600 }}>{label}</label>
        {required && <Required />}
        {help && <Help topic={label} text={help} />}
      </span>
      {children(id)}
      {hint && <span style={{ fontSize: 11.5, color: MUTED }}>{hint}</span>}
    </div>
  )
}

/** The badges that say what a method is and who may see it. */
export function OriginBadges({ method }: { method: MethodRow }) {
  const user = method.origin === 'user_entered'
  const style: React.CSSProperties = {
    display: 'inline-block', padding: '1px 7px', borderRadius: 10, fontSize: 11.5,
    border: '1px solid #e4e5e0', background: '#fbfbfa', marginRight: 4,
  }
  return (
    <span data-testid="origin-badges">
      {(method.visibility || 'catalogue') !== 'catalogue' && (
        <span data-testid="visibility-badge" style={style}>
          {VISIBILITY_LABEL[method.visibility!] || method.visibility}
        </span>
      )}
      {user && method.entry_status === 'draft' && (
        <span data-testid="draft-badge" style={{ ...style, background: '#fde7e4' }}>Draft</span>
      )}
      {user && <span data-testid="user-badge" style={{ ...style, background: '#f8eabe' }}>User-entered</span>}
      {user && (
        <span data-testid="review-badge" style={style}>
          {method.share_state === 'approved' ? 'Reviewed' : 'Not reviewed'}
        </span>
      )}
    </span>
  )
}

const OTHER = '__other__'

/**
 * A unit picker: a search box and a list grouped by dimension, each entry showing the label,
 * the UCUM code and the UO id. "Other unit (free text)" keeps what is typed and flags it.
 * Only the groups this field accepts are offered; the server checks again.
 */
function UnitPicker({ label, unitKey, catalogue, state, onChange, help }: {
  label: string; unitKey: UnitKey; catalogue: UnitCatalogue
  state: { value: string; free: boolean }
  onChange: (s: { value: string; free: boolean }) => void
  help?: string
}) {
  const [search, setSearch] = useState('')
  const allowed = catalogue.fields[unitKey] ?? null
  const needle = search.trim().toLowerCase()
  const shown = catalogue.units.filter((u) =>
    (allowed === null || allowed.includes(u.group))
    && (u.ucum === state.value || !needle
        || `${u.label} ${u.ucum} ${u.uo}`.toLowerCase().includes(needle)))
  return (
    <Labelled label={`${label} unit`} help={help ?? HELP.unit}>
      {(id) => (
        <>
          <input aria-label={`Search units for ${label.toLowerCase()}`} style={{ ...control, marginBottom: 4 }}
                 value={search} placeholder="Search units" onChange={(e) => setSearch(e.target.value)} />
          <select id={id} style={control} value={state.free ? OTHER : state.value}
                  onChange={(e) => onChange(e.target.value === OTHER
                    ? { value: '', free: true } : { value: e.target.value, free: false })}>
            <option value="">Not recorded</option>
            {catalogue.groups.filter((g) => shown.some((u) => u.group === g.id)).map((g) => (
              <optgroup key={g.id} label={g.label}>
                {shown.filter((u) => u.group === g.id).map((u) => (
                  <option key={u.ucum} value={u.ucum}>
                    {u.label} · {u.ucum} · {u.uo || 'no UO term'}
                  </option>
                ))}
              </optgroup>
            ))}
            <option value={OTHER}>Other unit (free text)</option>
          </select>
          {state.free && (
            <>
              <input aria-label={`Free-text unit for ${label.toLowerCase()}`} style={{ ...control, marginTop: 4 }}
                     value={state.value} maxLength={60} placeholder="Type the unit as written"
                     onChange={(e) => onChange({ value: e.target.value, free: true })} />
              <span style={{ fontSize: 11.5, color: MUTED }}>
                Saved as free text and flagged: it is not from the unit list.
              </span>
            </>
          )}
        </>
      )}
    </Labelled>
  )
}

export default function CustomMethodForm({ existing, sopText, ownKeIds, onSaved, onCancel }: {
  /** The method being edited; empty when adding a new one. */
  existing?: MethodRow
  /** The protocol reference the method already has, as it was typed. */
  sopText?: string
  /** Key events the method is already linked to, when editing. */
  ownKeIds?: string[]
  onSaved: (publicId: string) => void
  onCancel: () => void
}) {
  const editing = Boolean(existing)
  const [projects, setProjects] = useState<Project[]>([])
  const [kes, setKes] = useState<KeRow[]>([])
  const [keFilter, setKeFilter] = useState('')
  const [lookup, setLookup] = useState('')
  const [hits, setHits] = useState<WikiHit[]>([])
  const [lookupError, setLookupError] = useState('')
  const [extra, setExtra] = useState<KeRow[]>(
    (existing?.links ?? []).map((l) => ({ ke_id: l.ke_id, title: l.ke_title || '', level: l.ke_level || '' })))
  const [picked, setPicked] = useState<string[]>(ownKeIds ?? [])
  const [f, setF] = useState({
    title: existing?.title ?? '', description: existing?.description ?? '',
    measurement_principle: existing?.measurement_principle ?? '',
    analyte: existing?.analyte ?? '', sample_matrix: existing?.sample_matrix ?? '',
    test_system: existing?.test_system ?? '',
    study_type: existing?.study_type ?? '',
    limit_of_detection: existing?.limit_of_detection ?? '',
    limit_of_quantification: existing?.limit_of_quantification ?? '',
    uloq: existing?.uloq ?? '', dynamic_range: existing?.dynamic_range ?? '',
    readout_scale: existing?.readout_scale ?? '', readout_basis: existing?.readout_basis ?? '',
    readout_basis_note: existing?.readout_basis_note ?? '',
    controls: existing?.controls ?? '',
    lod_basis: existing?.lod_basis ?? '', loq_basis: existing?.loq_basis ?? '',
    uloq_basis: existing?.uloq_basis ?? '', domain_match: existing?.domain_match ?? '',
    saturation_note: existing?.saturation_note ?? '', interference_note: existing?.interference_note ?? '',
    applicability_domain: existing?.applicability_domain ?? '',
    precision_intra_assay: existing?.precision_intra_assay ?? '',
    precision_inter_assay: existing?.precision_inter_assay ?? '',
    tg_number: existing?.tg_number ?? '', tg_version: existing?.tg_version ?? '',
    gd_number: existing?.gd_number ?? '', demonstrated_taxon: existing?.demonstrated_taxon ?? '',
    window_of_sensitivity: existing?.window_of_sensitivity ?? '',
    method_type: existing?.method_type ?? '', complexity_level: existing?.complexity_level ?? '',
    assay_term_id: existing?.assay_term_id ?? '', assay_term_label: existing?.assay_term_label ?? '',
    sop_reference: sopText ?? '',
    source_kind: existing?.source_kind ?? '', source_doi: existing?.source_doi ?? '',
    source_url: existing?.source_url ?? '', source_basis: existing?.source_basis ?? '',
    validation_state: existing?.validation_state || 'unknown',
  })
  const catalogue = useUnits()
  const [unit, setUnit] = useState<Record<UnitKey, { value: string; free: boolean }>>(() =>
    Object.fromEntries(UNIT_ROWS.map(({ unit: k }) => [k, {
      value: existing?.[k] ?? '', free: Boolean(existing?.[`${k}_free` as const]) }])) as
      Record<UnitKey, { value: string; free: boolean }>)
  const [visibility, setVisibility] = useState<Visibility>(
    (existing?.visibility as Visibility) && existing?.visibility !== 'catalogue'
      ? (existing?.visibility as Visibility) : 'private')
  const [shareWith, setShareWith] = useState<string[]>([])
  const [consent, setConsent] = useState(Boolean(existing?.licence_consent))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    axios.get('/api/projects')
      .then((r) => {
        setProjects(r.data?.projects ?? [])
      })
      .catch(() => setProjects([]))
    axios.get('/api/kes')
      .then((r) => setKes(Array.isArray(r.data) ? r.data : []))
      .catch(() => setKes([]))
  }, [])

  // Look up AOP-Wiki key events as the title is typed, as on the new assessment page.
  useEffect(() => {
    const q = lookup.trim()
    if (q.length < 3) { setHits([]); setLookupError(''); return }
    let cancelled = false
    const t = setTimeout(() => {
      axios.get('/api/ke/search', { params: { q } })
        .then((r) => { if (!cancelled) { setHits(r.data?.results ?? []); setLookupError('') } })
        .catch((e) => { if (!cancelled) setLookupError(apiError(e, 'The AOP-Wiki lookup failed.')) })
    }, 350)
    return () => { cancelled = true; clearTimeout(t) }
  }, [lookup])

  const addHit = (h: WikiHit) => {
    if (!h.aop_wiki_id) return
    const id = h.aop_wiki_id
    setExtra((x) => x.some((k) => k.ke_id === id) ? x
      : [...x, { ke_id: id, title: h.title, level: h.biological_organization_level || '' }])
    setPicked((p) => p.includes(id) ? p : [...p, id])
    setLookup(''); setHits([])
  }

  const set = (key: keyof typeof f, value: string) => setF((old) => ({ ...old, [key]: value }))
  const toggle = (list: string[], id: string) =>
    list.includes(id) ? list.filter((x) => x !== id) : [...list, id]
  const listed = [...kes, ...extra.filter((x) => !kes.some((k) => k.ke_id === x.ke_id))]
  const shown = listed.filter((k) => !keFilter.trim()
    || `${k.ke_id} ${k.title}`.toLowerCase().includes(keFilter.trim().toLowerCase()))

  const missing = missingRequired(f, picked.length)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!f.title.trim()) return setError('A method needs a name.')
    if (picked.length === 0) return setError('Pick at least one key event the method measures.')
    if (visibility === 'projects' && shareWith.length === 0 && existing?.visibility !== 'projects') {
      return setError('Pick the projects to share the method with.')
    }
    if (visibility === 'platform' && !consent) {
      return setError(`Tick the consent line to share with all users under ${CONTRIBUTION_LICENCE}.`)
    }
    if (visibility !== 'private' && missing.length > 0) {
      return setError(`Fill the fields marked * before sharing (missing: ${missing.join(', ')}), `
                      + 'or keep it private as a draft.')
    }
    const units = Object.fromEntries(UNIT_ROWS.flatMap(({ unit: k }) => [
      [k, unit[k].value.trim()], [`${k}_free`, unit[k].free && unit[k].value.trim() !== '']]))
    const body = { ...f, ...units, ke_ids: picked }
    setBusy(true)
    try {
      let publicId = existing?.public_id ?? ''
      let id = existing?.id ?? ''
      if (editing) {
        await axios.patch(`/api/catalogue/custom-methods/${encodeURIComponent(id)}`, body)
      } else {
        const r = await axios.post('/api/catalogue/custom-methods', {
          ...body, visibility, project_ids: visibility === 'projects' ? shareWith : [], consent })
        onSaved(r.data?.method?.public_id ?? '')
        return
      }
      const kept = editing && existing?.visibility === visibility
        && (visibility !== 'projects' || shareWith.length === 0)
      if (id && !kept && (editing || visibility !== 'private')) {
        await axios.post(`/api/catalogue/custom-methods/${encodeURIComponent(id)}/visibility`,
          { visibility, project_ids: visibility === 'projects' ? shareWith : [], consent })
      }
      onSaved(publicId)
    } catch (err) {
      setError(apiError(err, 'The method could not be saved.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} aria-label={editing ? 'Edit a method' : 'Add a method'} noValidate
          style={{ border: '1px solid #e4e5e0', borderRadius: 10, padding: 14, margin: '10px 0 18px',
                   background: '#fbfbfa' }}>
      <h3 style={{ margin: '0 0 4px', fontSize: 15 }}>{editing ? 'Edit your method' : 'Add a method'}</h3>
      <p style={{ margin: '0 0 12px', fontSize: 12.5, color: MUTED, lineHeight: 1.5 }}>
        What you type is your own statement. It is shown as user-entered and not reviewed
        until a curator checks it, and it is private until you share it.
        Fields marked <span style={{ color: '#c0392b', fontWeight: 700 }}>*</span> are needed
        before it can be shared; until then it is saved as a draft.
      </p>
      {error && <div role="alert" style={{ color: '#8d3621', margin: '0 0 10px', fontSize: 13 }}>{error}</div>}

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
        <Labelled label="Name of the method" help={HELP.title} required>
          {(id) => <input id={id} style={control} value={f.title} maxLength={300}
                          onChange={(e) => set('title', e.target.value)} />}
        </Labelled>
        <Labelled label="Description and principle" help={HELP.description}>
          {(id) => <textarea id={id} style={control} rows={2} value={f.description}
                             onChange={(e) => set('description', e.target.value)} />}
        </Labelled>
        <Labelled label="Measurement principle" help={HELP.principle} required>
          {(id) => <input id={id} style={control} value={f.measurement_principle}
                          onChange={(e) => set('measurement_principle', e.target.value)} />}
        </Labelled>
        <Labelled label="Analyte" help={HELP.analyte}>
          {(id) => <input id={id} style={control} value={f.analyte}
                          onChange={(e) => set('analyte', e.target.value)} />}
        </Labelled>
        <Labelled label="Sample matrix" help={HELP.matrix}>
          {(id) => <input id={id} style={control} value={f.sample_matrix}
                          onChange={(e) => set('sample_matrix', e.target.value)} />}
        </Labelled>
        <Labelled label="Test system" help={HELP.system} hint="Species, cell line or tissue.">
          {(id) => <input id={id} style={control} value={f.test_system}
                          onChange={(e) => set('test_system', e.target.value)} />}
        </Labelled>
        <Labelled label="Study type" help={HELP.studyType}>
          {(id) => (
            <select id={id} style={control} value={f.study_type}
                    onChange={(e) => set('study_type', e.target.value)}>
              <option value="">Not stated</option>
              {STUDY_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
              {/* The legacy `human` is offered only to a row that already carries it. */}
              {f.study_type && !STUDY_TYPES.some((t) => t.value === f.study_type) && (
                <option value={f.study_type}>{studyTypeLabel(f.study_type)}</option>
              )}
            </select>
          )}
        </Labelled>
        <Labelled label="Limit of detection" help={HELP.lod}>
          {(id) => <input id={id} style={control} value={f.limit_of_detection}
                          onChange={(e) => set('limit_of_detection', e.target.value)} />}
        </Labelled>
        <UnitPicker label="Limit of detection" unitKey="lod_unit" catalogue={catalogue}
                    state={unit.lod_unit} onChange={(s) => setUnit((u) => ({ ...u, lod_unit: s }))} />
        <Labelled label="Limit of quantification" help={HELP.loq}>
          {(id) => <input id={id} style={control} value={f.limit_of_quantification}
                          onChange={(e) => set('limit_of_quantification', e.target.value)} />}
        </Labelled>
        <UnitPicker label="Limit of quantification" unitKey="loq_unit" catalogue={catalogue}
                    state={unit.loq_unit} onChange={(s) => setUnit((u) => ({ ...u, loq_unit: s }))} />
        <Labelled label="Upper limit of quantification" help={HELP.uloq}>
          {(id) => <input id={id} style={control} value={f.uloq}
                          onChange={(e) => set('uloq', e.target.value)} />}
        </Labelled>
        <UnitPicker label="Upper limit of quantification" unitKey="uloq_unit" catalogue={catalogue}
                    state={unit.uloq_unit} onChange={(s) => setUnit((u) => ({ ...u, uloq_unit: s }))} />
        <Labelled label="Dynamic range" help={HELP.range}>
          {(id) => <input id={id} style={control} value={f.dynamic_range}
                          onChange={(e) => set('dynamic_range', e.target.value)} />}
        </Labelled>
        <UnitPicker label="Dynamic range" unitKey="dynamic_range_unit" catalogue={catalogue}
                    state={unit.dynamic_range_unit}
                    onChange={(s) => setUnit((u) => ({ ...u, dynamic_range_unit: s }))} />
        <UnitPicker label="Readout" unitKey="readout_unit" catalogue={catalogue}
                    help={HELP.readoutUnit} state={unit.readout_unit}
                    onChange={(s) => setUnit((u) => ({ ...u, readout_unit: s }))} />
        <Labelled label="Readout scale" help={HELP.scale}>
          {(id) => (
            <select id={id} style={control} value={f.readout_scale}
                    onChange={(e) => set('readout_scale', e.target.value)}>
              <option value="">Not recorded</option>
              {catalogue.readout_scales.map((s) => <option key={s} value={s}>{SCALE_LABEL[s] ?? s}</option>)}
            </select>
          )}
        </Labelled>
        <Labelled label="Readout basis" help={HELP.readoutBasis}>
          {(id) => (
            <select id={id} style={control} value={f.readout_basis}
                    onChange={(e) => set('readout_basis', e.target.value)}>
              <option value="">Not recorded</option>
              {catalogue.readout_bases.map((s) => <option key={s} value={s}>{BASIS_LABEL[s] ?? s}</option>)}
            </select>
          )}
        </Labelled>
        <Labelled label="Readout basis note" hint="For example fold of vehicle, per cent of control, per mg protein.">
          {(id) => <input id={id} style={control} value={f.readout_basis_note} maxLength={300}
                          onChange={(e) => set('readout_basis_note', e.target.value)} />}
        </Labelled>
        <Labelled label="Controls the method requires" help={HELP.controls}>
          {(id) => <input id={id} style={control} value={f.controls}
                          onChange={(e) => set('controls', e.target.value)} />}
        </Labelled>
        {([['lod_basis', 'Basis of the limit of detection'],
           ['loq_basis', 'Basis of the limit of quantification'],
           ['uloq_basis', 'Basis of the upper limit of quantification']] as const).map(([k, label]) => (
          <Labelled key={k} label={label} help={HELP.perfBasis}>
            {(id) => (
              <select id={id} style={control} value={f[k]} onChange={(e) => set(k, e.target.value)}>
                <option value="">Not recorded</option>
                {PERFORMANCE_BASIS_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            )}
          </Labelled>
        ))}
        {DETAIL_FIELDS.map(([k, label]) => (
          <Labelled key={k} label={label} help={HELP.detail}>
            {(id) => <input id={id} style={control} value={f[k as keyof typeof f] ?? ''} maxLength={2000}
                            onChange={(e) => set(k as keyof typeof f, e.target.value)} />}
          </Labelled>
        ))}
        <Labelled label="Domain match" help={HELP.domainMatch}>
          {(id) => (
            <select id={id} style={control} value={f.domain_match}
                    onChange={(e) => set('domain_match', e.target.value)}>
              <option value="">Not recorded</option>
              {DOMAIN_MATCH_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          )}
        </Labelled>
        <Labelled label="Validation state" help={HELP.validation}>
          {(id) => (
            <select id={id} style={control} value={f.validation_state}
                    onChange={(e) => set('validation_state', e.target.value)}>
              {VALIDATION_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          )}
        </Labelled>
      </div>

      <fieldset style={{ margin: '12px 0 0', border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 12px' }}>
        <legend style={{ fontSize: 12.5, fontWeight: 600 }}>Source of the method</legend>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
          <Labelled label="Source kind" help={HELP.sourceKind} required>
            {(id) => (
              <select id={id} style={control} value={f.source_kind}
                      onChange={(e) => set('source_kind', e.target.value)}>
                <option value="">Choose…</option>
                {SOURCE_KIND_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            )}
          </Labelled>
          <Labelled label="DOI" help={HELP.doi}>
            {(id) => <input id={id} style={control} value={f.source_doi} placeholder="10.xxxx/yyyy"
                            onChange={(e) => set('source_doi', e.target.value)} />}
          </Labelled>
          <Labelled label="Link" help={HELP.link}>
            {(id) => <input id={id} style={control} value={f.source_url} placeholder="https://"
                            onChange={(e) => set('source_url', e.target.value)} />}
          </Labelled>
          <Labelled label="Basis" help={HELP.basis} hint="For example the SOP number or the vendor's protocol name.">
            {(id) => <input id={id} style={control} value={f.source_basis}
                            onChange={(e) => set('source_basis', e.target.value)} />}
          </Labelled>
          <Labelled label="Protocol reference (SOP)" help={HELP.sop}
                    hint="A protocols.io DOI, DB-ALM number, link or RRID.">
            {(id) => <input id={id} style={control} value={f.sop_reference} maxLength={500}
                            onChange={(e) => set('sop_reference', e.target.value)} />}
          </Labelled>
        </div>
      </fieldset>

      <fieldset style={{ margin: '12px 0 0', border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 12px' }}>
        <legend style={{ fontSize: 12.5, fontWeight: 600 }}>
          Key events it measures<Required /><Help topic="Key events it measures" text={HELP.kes} />
        </legend>
        <div style={{ marginBottom: 8 }}>
          <label htmlFor="ke-lookup" style={{ fontSize: 12, color: MUTED, fontWeight: 600 }}>
            Look up in AOP-Wiki
          </label>
          <Help topic="Look up in AOP-Wiki" text={HELP.lookup} />
          <input id="ke-lookup" style={{ ...control, marginTop: 3 }} value={lookup}
                 placeholder="Key event title, even if not assessed yet"
                 onChange={(e) => setLookup(e.target.value)} />
          {lookupError && <div role="status" style={{ fontSize: 12, color: '#8d3621', marginTop: 4 }}>{lookupError}</div>}
          {hits.length > 0 && (
            <ul aria-label="AOP-Wiki matches" style={{ listStyle: 'none', margin: '4px 0 0', padding: 0,
                                                      maxHeight: 150, overflowY: 'auto', fontSize: 13 }}>
              {hits.filter((h) => h.aop_wiki_id).map((h) => (
                <li key={h.guid} style={{ display: 'flex', gap: 8, alignItems: 'center', padding: '2px 0' }}>
                  <button type="button" style={button} aria-label={`Add KE ${h.aop_wiki_id}`}
                          onClick={() => addHit(h)}>Add</button>
                  <span>KE {h.aop_wiki_id} · {h.title}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <input aria-label="Filter key events" style={{ ...control, marginBottom: 6 }} value={keFilter}
               placeholder="Filter by id or title" onChange={(e) => setKeFilter(e.target.value)} />
        <div style={{ maxHeight: 150, overflowY: 'auto', fontSize: 13 }}>
          {listed.length === 0 && (
            <p style={{ margin: 0, color: MUTED }}>
              No key event is listed yet. Look one up in AOP-Wiki above.
            </p>
          )}
          {shown.map((k) => (
            <label key={k.ke_id} style={{ display: 'flex', gap: 6, alignItems: 'center', padding: '2px 0' }}>
              <input type="checkbox" checked={picked.includes(k.ke_id)}
                     onChange={() => setPicked((p) => toggle(p, k.ke_id))} />
              KE {k.ke_id}{k.title ? ` · ${k.title}` : ''}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset style={{ margin: '12px 0 0', border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 12px' }}>
        <legend style={{ fontSize: 12.5, fontWeight: 600 }}>
          Who can see it<Help topic="Who can see it" text={HELP.visibility} />
        </legend>
        <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 13 }}>
          <input type="radio" name="visibility" checked={visibility === 'private'}
                 onChange={() => setVisibility('private')} />
          Only me
        </label>
        <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 13 }}>
          <input type="radio" name="visibility" checked={visibility === 'projects'}
                 onChange={() => setVisibility('projects')} />
          Share with projects
        </label>
        {visibility === 'projects' && (
          <div role="group" aria-label="Projects to share with" style={{ margin: '4px 0 4px 22px', fontSize: 13 }}>
            {projects.map((p) => (
              <label key={p.id} style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                <input type="checkbox" checked={shareWith.includes(p.id)}
                       onChange={() => setShareWith((s) => toggle(s, p.id))} />
                {p.name}
              </label>
            ))}
          </div>
        )}
        <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 13 }}>
          <input type="radio" name="visibility" checked={visibility === 'platform'}
                 onChange={() => setVisibility('platform')} />
          All users: every approved user and project can see it
        </label>
        {visibility === 'platform' && (
          <label style={{ display: 'flex', gap: 6, alignItems: 'flex-start', margin: '4px 0 4px 22px',
                          fontSize: 12.5, lineHeight: 1.5 }}>
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            I agree that the text of this method is shared with all users of Ponder under
            {' '}{CONTRIBUTION_LICENCE}, and that they will see it as user-entered.
            User data is only available to platform administrators.
          </label>
        )}
      </fieldset>

      <div style={{ display: 'flex', gap: 8, marginTop: 14 }}>
        <button type="submit" style={{ ...button, background: '#3f464c', color: 'white' }} disabled={busy}>
          {busy ? 'Saving…' : editing ? 'Save changes' : 'Add method'}
        </button>
        <button type="button" style={button} onClick={onCancel}>Cancel</button>
        <span data-testid="entry-status" role="status" style={{ alignSelf: 'center', fontSize: 12.5, color: MUTED }}>
          {missing.length === 0
            ? 'Complete: it can be shared.'
            : `Saved as a draft until it has: ${missing.join(', ')}.`}
        </span>
      </div>
    </form>
  )
}
