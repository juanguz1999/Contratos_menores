<script setup>
import { onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue';
import Button from 'primevue/button';
import { Editor, EditorContent } from '@tiptap/vue-3';
import StarterKit from '@tiptap/starter-kit';
import TextAlign from '@tiptap/extension-text-align';
import Placeholder from '@tiptap/extension-placeholder';
import CharacterCount from '@tiptap/extension-character-count';
import { Fragment } from '@tiptap/pm/model';
import { Bold, AlignLeft, AlignCenter, AlignRight, AlignJustify, Heading1, List, ListOrdered, ListTree, Minus, IndentDecrease, IndentIncrease, ArrowDownUp, PaintBucket, Grid2X2, ArrowDownAZ, Pilcrow, Undo2, Redo2 } from '@lucide/vue';
import { jsonToLegacy, legacyToHtml } from './documentRichCodec.js';
import { ListBackspace, ParagraphFormats } from './documentRichExtensions.js';

const props = defineProps({ modelValue: { type: String, default: '' }, label: { type: String, required: true } });
const emit = defineEmits(['update:modelValue']);
const editor = shallowRef(null);
const showMarks = ref(false);
const selectionTick = ref(0);
let lastEmitted = null;

const toolGroups = [
  { label: 'Texto', tools: [['bold', 'Negrita', Bold], ['paragraph', 'Párrafo', AlignLeft], ['heading', 'Título', Heading1]] },
  { label: 'Listas', tools: [['bullet', 'Viñetas', List], ['dash', 'Guiones', Minus], ['number', 'Numeración', ListOrdered], ['multilevel', 'Multinivel', ListTree]] },
  { label: 'Sangría', tools: [['outdent', 'Reducir sangría', IndentDecrease], ['indent', 'Aumentar sangría', IndentIncrease]] },
  { label: 'Alineación', tools: [['left', 'Alinear a la izquierda', AlignLeft], ['center', 'Centrar', AlignCenter], ['right', 'Alinear a la derecha', AlignRight], ['justify', 'Justificar', AlignJustify]] },
  { label: 'Párrafo', tools: [['spacing', 'Interlineado', ArrowDownUp], ['shade', 'Sombreado', PaintBucket], ['border', 'Bordes', Grid2X2], ['sort', 'Ordenar lista', ArrowDownAZ], ['marks', 'Mostrar marcas', Pilcrow]] },
  { label: 'Historial', tools: [['undo', 'Deshacer', Undo2], ['redo', 'Rehacer', Redo2]] },
];
function nodeType() { return editor.value?.isActive('listItem') ? 'listItem' : editor.value?.isActive('heading') ? 'heading' : 'paragraph'; }
function updateFormat(key, value) { editor.value?.chain().focus().updateAttributes(nodeType(), { [key]: value }).run(); }
function sortList() {
  editor.value?.chain().focus().command(({ state, tr, dispatch }) => {
    const { $from } = state.selection;
    for (let depth = $from.depth; depth > 0; depth--) {
      const node = $from.node(depth);
      if (!['bulletList', 'orderedList'].includes(node.type.name)) continue;
      const sorted = [...node.content.content].sort((a, b) => a.textContent.localeCompare(b.textContent, 'es', { sensitivity: 'base' }));
      const position = $from.before(depth);
      dispatch?.(tr.replaceWith(position, position + node.nodeSize, node.type.create(node.attrs, Fragment.fromArray(sorted))));
      return true;
    }
    return false;
  }).run();
}
function format(action) {
  const instance = editor.value;
  if (!instance) return;
  if (action === 'bold') instance.chain().focus().toggleBold().run();
  else if (action === 'paragraph') {
    if (instance.isActive('orderedList')) instance.chain().focus().toggleOrderedList().run();
    else if (instance.isActive('bulletList')) instance.chain().focus().toggleBulletList().run();
    instance.chain().focus().setParagraph().run();
  }
  else if (action === 'heading') instance.chain().focus().toggleHeading({ level: 3 }).run();
  else if (action === 'bullet') {
    if (instance.isActive('bulletList', { listStyle: 'bullet' })) instance.chain().focus().toggleBulletList().run();
    else {
      if (!instance.isActive('bulletList')) instance.chain().focus().toggleBulletList().run();
      instance.chain().focus().updateAttributes('bulletList', { listStyle: 'bullet' }).run();
    }
  }
  else if (action === 'dash') {
    if (instance.isActive('bulletList', { listStyle: 'dash' })) instance.chain().focus().toggleBulletList().run();
    else {
      if (!instance.isActive('bulletList')) instance.chain().focus().toggleBulletList().run();
      instance.chain().focus().updateAttributes('bulletList', { listStyle: 'dash' }).run();
    }
  } else if (action === 'number') instance.chain().focus().toggleOrderedList().run();
  else if (action === 'multilevel' || action === 'indent' || action === 'outdent') {
    if (instance.isActive('listItem')) {
      if (action === 'outdent') instance.chain().focus().liftListItem('listItem').run();
      else instance.chain().focus().sinkListItem('listItem').run();
      return;
    }
    const attrs = instance.getAttributes(nodeType());
    updateFormat('indent', Math.max(0, Math.min(5, Number(attrs.indent || 0) + (action === 'outdent' ? -1 : 1))));
  } else if (['left', 'center', 'right', 'justify'].includes(action)) instance.chain().focus().setTextAlign(action).run();
  else if (action === 'spacing') { const current = String(instance.getAttributes(nodeType()).spacing || '1'); updateFormat('spacing', ({ '1': '1.5', '1.5': '2', '2': '1' })[current]); }
  else if (action === 'shade' || action === 'border') updateFormat(action, !instance.getAttributes(nodeType())[action]);
  else if (action === 'sort') sortList();
  else if (action === 'marks') showMarks.value = !showMarks.value;
  else if (action === 'undo') instance.chain().focus().undo().run();
  else if (action === 'redo') instance.chain().focus().redo().run();
}
function active(action) {
  selectionTick.value;
  const instance = editor.value;
  if (!instance) return false;
  if (action === 'marks') return showMarks.value;
  if (action === 'bold') return instance.isActive('bold');
  if (action === 'heading') return instance.isActive('heading', { level: 3 });
  if (action === 'bullet') return instance.isActive('bulletList', { listStyle: 'bullet' });
  if (action === 'dash') return instance.isActive('bulletList', { listStyle: 'dash' });
  if (action === 'number') return instance.isActive('orderedList');
  if (['left', 'center', 'right', 'justify'].includes(action)) return instance.isActive({ textAlign: action });
  return false;
}
onMounted(() => {
  editor.value = new Editor({
    extensions: [StarterKit.configure({ heading: { levels: [3] } }), TextAlign.configure({ types: ['paragraph', 'heading', 'listItem'] }), Placeholder.configure({ placeholder: 'Escriba el contenido de este apartado…' }), CharacterCount.configure({ limit: 12000 }), ParagraphFormats, ListBackspace],
    content: legacyToHtml(props.modelValue),
    editorProps: { attributes: { class: 'de-rich__content', 'aria-label': props.label, role: 'textbox', 'aria-multiline': 'true', spellcheck: 'true' } },
    onUpdate: ({ editor: instance }) => { const value = jsonToLegacy(instance.getJSON(), true); lastEmitted = value; emit('update:modelValue', value); },
    onSelectionUpdate: () => { selectionTick.value++; },
  });
});
onBeforeUnmount(() => editor.value?.destroy());
watch(() => props.modelValue, value => {
  if (!editor.value || value === lastEmitted || value === jsonToLegacy(editor.value.getJSON())) return;
  editor.value.commands.setContent(legacyToHtml(value), { emitUpdate: false });
});
</script>

<template>
  <div class="de-rich de-rich--tiptap">
    <div class="de-rich__tools" role="toolbar" :aria-label="`Formato de ${label}`">
      <div v-for="group in toolGroups" :key="group.label" class="de-rich__tool-group" role="group" :aria-label="group.label">
        <Button v-for="[action, text, icon] in group.tools" :key="action" type="button" severity="secondary" text size="small" :aria-label="text" :title="text" :aria-pressed="active(action)" @mousedown.prevent @click="format(action)"><component :is="icon" class="de-rich__icon" :size="17" :stroke-width="2" aria-hidden="true" /><span class="de-rich__label">{{ text }}</span></Button>
      </div>
    </div>
    <EditorContent :editor="editor" class="de-rich__body" :class="{ 'de-rich__body--marks': showMarks }" />
    <div class="de-rich__foot"><span>Negrita, títulos, listas y formato de párrafo se conservarán en el documento.</span><span>{{ modelValue.length.toLocaleString('es-PE') }} / 12 000</span></div>
  </div>
</template>
