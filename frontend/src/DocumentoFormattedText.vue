<script setup>
import { computed } from 'vue';
import { inlineHtml, inlineRichText, legacyToHtml } from './documentRichCodec.js';

const props = defineProps({ text: { type: String, default: '' }, inlineMode: { type: Boolean, default: false } });
const inline = computed(() => props.inlineMode ? inlineRichText(props.text) : null);
const html = computed(() => inline.value ? inlineHtml(inline.value.text) : legacyToHtml(props.text));
</script>

<template><span v-if="inline" class="de-formatted de-formatted--inline" v-html="html"></span><div v-else class="de-formatted" v-html="html"></div></template>
