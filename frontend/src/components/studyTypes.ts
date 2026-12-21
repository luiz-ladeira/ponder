/**
 * The kinds of study a method belongs to. `study_type` on a method and the
 * `study_type` filter use these exact strings (docs/roadmap/ker_workspace_contract.md).
 */
export const STUDY_TYPES: { value: string; label: string }[] = [
  { value: 'in vitro', label: 'In vitro' },
  { value: 'in vivo', label: 'In vivo' },
  { value: 'ex vivo', label: 'Ex vivo' },
  { value: 'in silico', label: 'In silico' },
  { value: 'in chemico', label: 'In chemico' },
  { value: 'human observational', label: 'Human observational (epidemiological)' },
  { value: 'clinical', label: 'Clinical' },
  { value: 'ecological', label: 'Ecological' },
  { value: 'other/unclear', label: 'Other or unclear' },
]

/** The label for a stored value; a legacy or unknown value (such as `human`) is shown as stored. */
export function studyTypeLabel(value: string | null | undefined): string {
  return STUDY_TYPES.find((t) => t.value === value)?.label ?? (value || '')
}
