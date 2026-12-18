<script setup>
import { computed } from 'vue';
import Button from 'primevue/button';

const props = defineProps({ state: { type: Object, required: true } });
const candidates = computed(() => props.state.candidates || []);
const exact = computed(() => candidates.value.length > 0 && candidates.value[0].score === 100);
</script>

<template>
  <section class="card dv-vincular" aria-labelledby="dv-vincular-titulo">
    <div class="dv-section-heading">
      <span class="dv-eyebrow">SIGUIENTE PASO · GENERAR EXPEDIENTE</span>
      <h2 id="dv-vincular-titulo">{{ exact ? 'Confirme el requerimiento y genere el expediente' : 'Verifique el requerimiento en SAFNET' }}</h2>
      <p>{{ exact ? 'El nombre coincide 100/100. Confirme el número antes de vincular este TDR/EETT.' : 'No encontramos un requerimiento aprobado con el mismo nombre. Compruebe en SAFNET si ya está inscrito y aprobado.' }}</p>
    </div>
    <p v-if="state.testMode" class="notice warning">Habilitación de prueba: este PDF no tiene firmas digitales. El vínculo servirá para probar el flujo.</p>
    <ul v-if="candidates.length" class="dv-candidatos">
      <li v-for="candidate in candidates" :key="candidate.number">
        <div class="dv-candidato-info">
          <div class="dv-candidato-meta"><strong>{{ candidate.number }}</strong><span class="dv-candidato-destacado">Afinidad {{ candidate.score }}/100</span></div>
          <h3>{{ candidate.object }}</h3>
          <p>Área del requerimiento: {{ candidate.area }} · Aprobado {{ candidate.date }}<template v-if="candidate.amount"> · {{ candidate.amount }}</template></p>
        </div>
        <form :action="`/requerimientos/${encodeURIComponent(candidate.number)}/crear-expediente`" method="post" data-busy-text="Generando expediente…" :data-confirm="`¿Generar el expediente del requerimiento ${candidate.number} con ${state.code}? El vínculo no se puede deshacer.`">
          <input type="hidden" name="compania" :value="candidate.company || ''" />
          <input type="hidden" name="tdr_firmado_id" :value="state.id" />
          <input type="hidden" name="volver" :value="`/documentos-tecnicos/${state.id}`" />
          <Button type="submit" size="small">Generar expediente</Button>
        </form>
      </li>
    </ul>
    <p v-else class="dv-candidatos-vacio" role="status">{{ state.error || 'Si el requerimiento ya está inscrito y aprobado en SAFNET, búsquelo por número. Si aún no aparece, revise su registro y aprobación.' }} <a href="/requerimientos">Consultar requerimientos</a>.</p>
  </section>
</template>
