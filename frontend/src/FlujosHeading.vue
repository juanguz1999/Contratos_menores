<script setup>
import ProcessIntro from './ProcessIntro.vue';

const sections = [
  { href: '#reglas-documentos', label: 'Revisión TDR/EETT' },
  { href: '#notificaciones-ssoma', label: 'Avisos SSOMA' },
  { href: '#flujo-ficha', label: 'Aprobación de ficha' },
  { href: '#rutas-firma', label: 'Firmas digitales' },
  { href: '#flujo-expediente', label: 'Aprobación del expediente' },
];
</script>

<template>
  <div class="flujos-heading">
    <ProcessIntro class="ds-view-hero--brand" kicker="CONFIGURACIÓN DE TRÁMITES"
      title="Flujos de aprobación y firma"
      description="Defina quién participa en cada trámite. La revisión técnica es paralela; las firmas y aprobaciones siguen el orden configurado."
      action-url="/admin/usuarios" action-label="Asignar roles" />
    <nav class="flujos-heading__nav" aria-label="Secciones de flujos">
      <a v-for="section in sections" :key="section.href" :href="section.href">{{ section.label }}</a>
    </nav>
  </div>
</template>

<style scoped>
.flujos-heading { margin-bottom: 24px; min-width: 0; }
.flujos-heading__nav {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 12px;
  margin-top: 12px;
  border: 1px solid var(--c-border);
  border-radius: 12px;
  background: var(--c-surface);
}
.flujos-heading__nav a {
  display: flex;
  align-items: center;
  min-height: 44px;
  padding: 10px 14px;
  border-radius: 8px;
  color: var(--c-text);
  background: var(--c-surface-2);
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
  text-decoration: none;
}
.flujos-heading__nav a:is(:hover, :focus-visible) {
  color: var(--c-brand-text);
  background: var(--c-hover);
  outline: 2px solid var(--c-brand-text);
  outline-offset: 2px;
}
@media (max-width: 600px) {
  .flujos-heading__nav { padding: 8px; }
  .flujos-heading__nav a { flex: 1 1 100%; }
}
</style>
