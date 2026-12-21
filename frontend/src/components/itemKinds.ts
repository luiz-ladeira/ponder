/** The three kinds of stored assessment that share one Edit card, and what each deletes and leaves. */
export type ItemKind = 'evaluation' | 'ke_eval' | 'aop_eval'

/** What each kind deletes and what it leaves, in the words of the confirmation. */
export const DELETE_TEXT: Record<ItemKind, { noun: string; leaves: string }> = {
  evaluation: {
    noun: 'KER assessment',
    leaves: 'Key events and AOPs stay. An AOP that listed this relationship keeps it, shown as not yet assessed. '
      + 'The statements it found stay in Evidence.',
  },
  ke_eval: {
    noun: 'key event assessment',
    leaves: 'KER assessments and AOPs stay, even those that contain this key event.',
  },
  aop_eval: {
    noun: 'AOP',
    leaves: 'Its KER assessments and key events stay and can be used again.',
  },
}

export const VISIBILITY_PATH: Record<ItemKind, (id: string) => string> = {
  evaluation: (id) => `/api/evaluation/${encodeURIComponent(id)}/visibility`,
  ke_eval: (id) => `/api/ke-eval/${encodeURIComponent(id)}/visibility`,
  aop_eval: (id) => `/api/aop/${encodeURIComponent(id)}/visibility`,
}

/** Where an administrator moves an item between projects. */
export const PROJECTS_PATH: Record<ItemKind, (id: string) => string> = {
  evaluation: (id) => `/api/admin/evaluations/${encodeURIComponent(id)}/project`,
  ke_eval: (id) => `/api/admin/items/ke_eval/${encodeURIComponent(id)}/projects`,
  aop_eval: (id) => `/api/admin/items/aop_eval/${encodeURIComponent(id)}/projects`,
}
