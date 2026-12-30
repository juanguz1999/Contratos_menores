export function criteriaCounts(provider) {
  const values = Object.values(provider.criteria || {});
  return {
    failed: values.filter(value => value === 'NO_CUMPLE').length,
    unproven: values.filter(value => value === 'NO_ACREDITADO').length,
    pending: values.filter(value => value === 'REQUIERE_SUBSANACION').length,
  };
}

export function hasAiDetails(provider) {
  return Boolean(provider.ai && (
    provider.ai.strengths?.length || provider.ai.weaknesses?.length || provider.ai.justification
  ));
}

export function missingAnalysisMessage(provider) {
  if (!provider.evaluated) return 'Aún no hay evaluación técnica de este proveedor.';
  return `La recomendación actual no incluyó un comentario para este proveedor. Sus ${provider.criteriaTotal} requisitos evaluados sí están disponibles arriba. Actualice la recomendación para solicitar un nuevo resumen.`;
}
