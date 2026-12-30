import { createApp } from 'vue';
import PrimeVue from 'primevue/config';
import { primeVueOptions } from './theme';
import ExpedienteResumenDocs from './ExpedienteResumenDocs.vue';
import ExpedienteHistorial from './ExpedienteHistorial.vue';
import ExpedienteTabs from './ExpedienteTabs.vue';
import ExpedienteAprobacion from './ExpedienteAprobacion.vue';
import ExpedienteFicha from './ExpedienteFicha.vue';
import ExpedienteResumenInfo from './ExpedienteResumenInfo.vue';
import OrganizacionCreador from './OrganizacionCreador.vue';
import ExpedienteCabecera from './ExpedienteCabecera.vue';
import ExpedienteOrden from './ExpedienteOrden.vue';
import ExpedienteSeleccionDecision from './ExpedienteSeleccionDecision.vue';
import ExpedienteResumenGestion from './ExpedienteResumenGestion.vue';
import ExpedienteProveedorRegistro from './ExpedienteProveedorRegistro.vue';
import ExpedienteSeleccionIA from './ExpedienteSeleccionIA.vue';
import ExpedienteRecepcion from './ExpedienteRecepcion.vue';
import ExpedienteProveedoresParticipantes from './ExpedienteProveedoresParticipantes.vue';
import ExpedienteComparacion from './ExpedienteComparacion.vue';
import ExpedienteRecomendacion from './ExpedienteRecomendacion.vue';
import ExpedienteInvitaciones from './ExpedienteInvitaciones.vue';
import ExpedienteEvaluacionProveedores from './ExpedienteEvaluacionProveedores.vue';

const headerRoot = document.getElementById('expediente-cabecera-vue');
if (headerRoot) createApp(ExpedienteCabecera, { state: JSON.parse(headerRoot.dataset.state || '{}') }).mount(headerRoot);
const root = document.getElementById('expediente-resumen-docs-vue');
const creatorRoot = document.getElementById('expediente-creador-vue');
if (creatorRoot) createApp(OrganizacionCreador, { creador: JSON.parse(creatorRoot.dataset.state || '{}') }).mount(creatorRoot);
if (root) {
  const state = JSON.parse(root.dataset.state || '{}');
  createApp(ExpedienteResumenDocs, { state }).use(PrimeVue, primeVueOptions).mount(root);
}
const historyRoot = document.getElementById('expediente-historial-vue');
if (historyRoot) {
  const state = JSON.parse(historyRoot.dataset.state || '{}');
  createApp(ExpedienteHistorial, { state }).use(PrimeVue, primeVueOptions).mount(historyRoot);
}
const tabsRoot = document.getElementById('expediente-tabs-vue');
if (tabsRoot) {
  const state = JSON.parse(tabsRoot.dataset.state || '{}');
  createApp(ExpedienteTabs, { state }).use(PrimeVue, primeVueOptions).mount(tabsRoot);
}
const approvalRoot = document.getElementById('expediente-aprobacion-vue');
if (approvalRoot) {
  const state = JSON.parse(approvalRoot.dataset.state || '{}');
  createApp(ExpedienteAprobacion, { state }).use(PrimeVue, primeVueOptions).mount(approvalRoot);
}
const budgetRoot = document.getElementById('expediente-ficha-vue');
if (budgetRoot) {
  const state = JSON.parse(budgetRoot.dataset.state || '{}');
  createApp(ExpedienteFicha, { state }).use(PrimeVue, primeVueOptions).mount(budgetRoot);
}
const infoRoot = document.getElementById('expediente-resumen-info-vue');
if (infoRoot) {
  const state = JSON.parse(infoRoot.dataset.state || '{}');
  createApp(ExpedienteResumenInfo, { state }).use(PrimeVue, primeVueOptions).mount(infoRoot);
}
const orderRoot = document.getElementById('expediente-orden-vue');
if (orderRoot) {
  const state = JSON.parse(orderRoot.dataset.state || '{}');
  createApp(ExpedienteOrden, { state }).use(PrimeVue, primeVueOptions).mount(orderRoot);
}
const decisionRoot = document.getElementById('expediente-seleccion-decision-vue');
if (decisionRoot) {
  const state = JSON.parse(decisionRoot.dataset.state || '{}');
  createApp(ExpedienteSeleccionDecision, { state }).use(PrimeVue, primeVueOptions).mount(decisionRoot);
}
const managementRoot = document.getElementById('expediente-resumen-gestion-vue');
if (managementRoot) {
  const state = JSON.parse(managementRoot.dataset.state || '{}');
  createApp(ExpedienteResumenGestion, { state }).use(PrimeVue, primeVueOptions).mount(managementRoot);
}
const providerRegisterRoot = document.getElementById('expediente-proveedor-registro-vue');
if (providerRegisterRoot) {
  const state = JSON.parse(providerRegisterRoot.dataset.state || '{}');
  createApp(ExpedienteProveedorRegistro, { state }).use(PrimeVue, primeVueOptions).mount(providerRegisterRoot);
}
const providerListRoot = document.getElementById('expediente-proveedores-registro-vue');
if (providerListRoot) {
  const state = JSON.parse(providerListRoot.dataset.state || '{}');
  createApp(ExpedienteProveedoresParticipantes, { state, mode: 'registration' }).use(PrimeVue, primeVueOptions).mount(providerListRoot);
}
const selectionAiRoot = document.getElementById('expediente-seleccion-ia-vue');
if (selectionAiRoot) {
  const state = JSON.parse(selectionAiRoot.dataset.state || '{}');
  createApp(ExpedienteSeleccionIA, { state }).use(PrimeVue, primeVueOptions).mount(selectionAiRoot);
}
const receptionRoot = document.getElementById('expediente-recepcion-vue');
if (receptionRoot) {
  const state = JSON.parse(receptionRoot.dataset.state || '{}');
  createApp(ExpedienteRecepcion, { state }).use(PrimeVue, primeVueOptions).mount(receptionRoot);
}
const participantsRoot = document.getElementById('expediente-proveedores-participantes-vue');
if (participantsRoot) {
  const state = JSON.parse(participantsRoot.dataset.state || '{}');
  createApp(ExpedienteProveedoresParticipantes, { state, mode: participantsRoot.dataset.mode || 'quotation' }).use(PrimeVue, primeVueOptions).mount(participantsRoot);
}
const comparisonRoot = document.getElementById('expediente-comparacion-vue');
if (comparisonRoot) {
  const state = JSON.parse(comparisonRoot.dataset.state || '{}');
  createApp(ExpedienteComparacion, { state }).use(PrimeVue, primeVueOptions).mount(comparisonRoot);
}
const recommendationRoot = document.getElementById('expediente-recomendacion-vue');
if (recommendationRoot) {
  const state = JSON.parse(recommendationRoot.dataset.state || '{}');
  createApp(ExpedienteRecomendacion, { state }).use(PrimeVue, primeVueOptions).mount(recommendationRoot);
}
const invitationsRoot = document.getElementById('expediente-invitaciones-vue');
if (invitationsRoot) {
  const state = JSON.parse(invitationsRoot.dataset.state || '{}');
  createApp(ExpedienteInvitaciones, { state }).use(PrimeVue, primeVueOptions).mount(invitationsRoot);
}
const providerEvaluationsRoot = document.getElementById('expediente-evaluacion-proveedores-vue');
if (providerEvaluationsRoot) {
  const state = JSON.parse(providerEvaluationsRoot.dataset.state || '{}');
  createApp(ExpedienteEvaluacionProveedores, { state }).use(PrimeVue, primeVueOptions).mount(providerEvaluationsRoot);
}
