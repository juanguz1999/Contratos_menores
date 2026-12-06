<script setup>
import Button from 'primevue/button';
import BackLink from './BackLink.vue';

defineProps({
  kicker: { type: String, required: true },
  title: { type: String, required: true },
  description: { type: String, required: true },
  backUrl: { type: String, default: '' },
  backLabel: { type: String, default: '' },
  actionUrl: { type: String, default: '' },
  actionLabel: { type: String, default: '' },
});
</script>

<template>
  <section class="editor-entry ds-view-hero" :aria-label="title">
    <div v-if="backUrl || actionUrl" class="editor-entry__top" :class="{ 'editor-entry__top--end': !backUrl }">
      <BackLink v-if="backUrl" :href="backUrl" :label="backLabel" />
      <Button v-if="actionUrl" as="a" :href="actionUrl" :label="actionLabel" severity="secondary" outlined size="small" />
    </div>
    <div class="editor-entry__body">
      <div class="editor-entry__copy"><span class="editor-entry__eyebrow">{{ kicker }}</span><h2>{{ title }}</h2><p>{{ description }}</p></div>
      <slot name="aside" />
    </div>
  </section>
</template>
