/**
 * Units for the methods catalogue: the one list the server serves (GET /catalogue/units).
 *
 * A unit is a UCUM code with its Units of Measurement Ontology (UO) id beside it. A unit that
 * is not in the list is kept as free text and flagged. The list is never mirrored here: the
 * form and the panel read what the server sends, so they cannot drift from it.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'

export interface UnitItem { ucum: string; label: string; uo: string; group: string }

export interface UnitCatalogue {
  groups: { id: string; label: string }[]
  units: UnitItem[]
  /** The dimension groups each unit column accepts; null means any. */
  fields: Record<string, string[] | null>
  readout_scales: string[]
  readout_bases: string[]
}

/** A value column, its unit column and the words the interface uses for them. */
export const UNIT_ROWS = [
  { value: 'limit_of_detection', unit: 'lod_unit', label: 'Limit of detection' },
  { value: 'limit_of_quantification', unit: 'loq_unit', label: 'Limit of quantification' },
  { value: 'uloq', unit: 'uloq_unit', label: 'Upper limit of quantification' },
  { value: 'dynamic_range', unit: 'dynamic_range_unit', label: 'Dynamic range' },
  { value: '', unit: 'readout_unit', label: 'Readout' },
] as const

export type UnitKey = typeof UNIT_ROWS[number]['unit']

export const SCALE_LABEL: Record<string, string> = {
  ratio: 'Ratio (true zero)', interval: 'Interval', ordinal: 'Ordinal (ranked)',
  count: 'Count', binary: 'Binary (yes or no)', nominal: 'Nominal (categories)',
  censored: 'Censored (below or above a limit)',
}

export const BASIS_LABEL: Record<string, string> = {
  absolute: 'Absolute', relative_to_control: 'Relative to a control', other: 'Other (say what in the note)',
}

const EMPTY: UnitCatalogue = { groups: [], units: [], fields: {}, readout_scales: [], readout_bases: [] }
let cached: UnitCatalogue | null = null

/** The unit list, fetched once. Empty while loading or when the server cannot be reached. */
export function useUnits(): UnitCatalogue {
  const [list, setList] = useState<UnitCatalogue>(cached ?? EMPTY)
  useEffect(() => {
    if (cached) return
    let alive = true
    axios.get('/api/catalogue/units')
      .then((r) => {
        if (!alive || !Array.isArray(r?.data?.units) || r.data.units.length === 0) return
        cached = r.data as UnitCatalogue
        setList(cached)
      })
      .catch(() => undefined)
    return () => { alive = false }
  }, [])
  return list
}

/** The listed unit for a stored code, if the list knows it. */
export const unitOf = (list: UnitCatalogue, code: string) => list.units.find((u) => u.ucum === code)

/** Test hook: forget the fetched list. */
export const forgetUnits = () => { cached = null }
