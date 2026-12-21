<script setup>
import { computed } from 'vue';
import CompletadoIASetting from './CompletadoIASetting.vue';

const props = defineProps({ state: { type: Object, required: true } });
const erpError = computed(() => props.state.erpEnabled && props.state.erpStatus === 'error');
const active = computed(() => Number(props.state.erpEnabled && !erpError.value) + Number(props.state.aiEnabled) + Number(props.state.entraEnabled));
const services = computed(() => [
  {
    icon: 'ERP', name: 'ERP Spring', description: 'Origen de los requerimientos aprobados. El sistema los consulta en modo de solo lectura.',
    status: erpError.value ? 'Sin conexión' : props.state.erpEnabled ? 'Activo' : 'No activo',
    statusClass: erpError.value ? 'danger' : props.state.erpEnabled ? 'ok' : 'neutral',
    impact: erpError.value ? 'No se pueden consultar requerimientos ni crear expedientes nuevos hasta que TI restablezca la conexión.' : props.state.erpEnabled ? 'Puede consultar requerimientos aprobados y generar expedientes desde ellos.' : 'No se pueden consultar requerimientos ni crear expedientes nuevos.',
    link: '/requerimientos', linkText: 'Ir a Requerimientos', error: erpError.value ? props.state.erpMessage : '', technical: erpError.value ? props.state.erpTechnical : ''
  },
  {
    icon: 'IA', name: 'Evaluación con IA', description: 'Compara criterios del TDR/EETT con los documentos de cada proveedor.',
    status: props.state.aiEnabled ? 'Activo' : 'No activo', statusClass: props.state.aiEnabled ? 'ok' : 'neutral',
    impact: props.state.aiEnabled ? 'El analista puede solicitar una evaluación y revisar el resultado antes de decidir.' : 'La evaluación se realiza manualmente; «Evaluar con IA» no está disponible.'
  },
  {
    icon: '365', name: 'Microsoft 365', description: 'Inicio de sesión corporativo mediante Microsoft Entra ID.',
    status: props.state.entraEnabled ? 'Activo' : 'No activo', statusClass: props.state.entraEnabled ? 'ok' : 'neutral',
    impact: props.state.entraEnabled ? 'El personal ingresa con su cuenta corporativa y aparece en Usuarios y roles tras su primer acceso.' : 'El inicio de sesión corporativo no está disponible hasta que TI active la conexión.',
    link: '/admin/usuarios', linkText: 'Ir a Usuarios y roles'
  },
  {
    icon: 'SP', name: 'SharePoint', description: 'Repositorio documental previsto para el expediente electrónico.',
    status: 'Próxima fase', statusClass: 'info', impactLabel: 'Situación actual',
    impact: 'Los PDF se guardan en este sistema. SharePoint todavía no forma parte del flujo.', future: true
  }
]);
const settings = [
  { href: '/admin/correos', title: 'Correos del sistema', description: 'Controle los envíos y edite la plantilla HTML de las notificaciones.' },
  { href: '/admin/usuarios', title: 'Usuarios y roles', description: 'Defina quién accede y qué funciones puede realizar.' },
  { href: '/admin/flujos', title: 'Flujos de aprobación', description: 'Configure los roles y el orden de revisión, aprobación y firma.' },
  { href: '/admin/asignaciones', title: 'Asignar analistas', description: 'Indique quién revisa cada TDR/EETT y gestiona cada expediente.' }
];
</script>

<template>
  <div class="ig-page">
    <header class="ig-intro ds-page-feature">
      <div><span class="eyebrow">ESTADO DEL SISTEMA</span><h2>Conexiones y servicios</h2><p>Vea qué está disponible y cómo afecta al trabajo diario. Las conexiones técnicas las administra TI.</p></div>
      <a class="btn ghost sm" href="/auditoria">Ver auditoría</a>
    </header>
    <div class="ig-summary" aria-label="Resumen de integraciones">
      <div><strong>{{ active }}</strong><span>Servicios activos</span></div>
      <div><strong>{{ 3 - active }}</strong><span>Sin servicio</span></div>
      <div><strong>1</strong><span>Próxima fase</span></div>
    </div>
    <section class="ig-grid" aria-label="Estado de las integraciones">
      <article v-for="service in services" :key="service.name" class="ig-service" :class="{ 'ig-service-error': service.error, 'ig-service-future': service.future }">
        <div class="ig-service-head"><span class="ig-icon">{{ service.icon }}</span><span class="status" :class="service.statusClass">{{ service.status }}</span></div>
        <h3>{{ service.name }}</h3><p>{{ service.description }}</p>
        <div class="ig-impact"><b>{{ service.impactLabel || 'En el trabajo diario' }}</b><span>{{ service.impact }}</span></div>
        <p v-if="service.error" class="integration-error" role="status">{{ service.error }}</p>
        <details v-if="service.technical" class="integration-error-detail"><summary>Ver detalle técnico</summary><code>{{ service.technical }}</code></details>
        <a v-if="service.link" class="ig-link" :href="service.link">{{ service.linkText }} <span aria-hidden="true">→</span></a>
      </article>
    </section>
    <section class="ig-settings" aria-labelledby="ig-vue-settings-title">
      <CompletadoIASetting :enabled="state.aiCompletionEnabled" :version="state.aiCompletionVersion" :available="state.aiEnabled" />
      <div class="ig-settings-head"><span class="eyebrow">ADMINISTRACIÓN</span><h2 id="ig-vue-settings-title">Ajustes de la aplicación</h2><p>Estos cambios sí se realizan desde el sistema.</p></div>
      <div class="ig-settings-grid">
        <a v-for="(setting, index) in settings" :key="setting.href" :href="setting.href"><span class="ig-settings-num">{{ String(index + 1).padStart(2, '0') }}</span><b>{{ setting.title }}</b><span>{{ setting.description }}</span><span class="ig-settings-arrow" aria-hidden="true">→</span></a>
      </div>
    </section>
  </div>
</template>
