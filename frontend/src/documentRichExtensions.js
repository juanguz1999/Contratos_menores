import { Extension } from '@tiptap/core';

export const ParagraphFormats = Extension.create({
  name: 'paragraphFormats',
  addGlobalAttributes() {
    return [
      { types: ['paragraph', 'heading', 'listItem'], attributes: {
        indent: { default: 0, parseHTML: el => Number(el.getAttribute('data-indent') || 0), renderHTML: attrs => attrs.indent ? { 'data-indent': attrs.indent, style: `margin-left:${Math.min(5, attrs.indent) * 22}px` } : {} },
        spacing: { default: null, parseHTML: el => el.getAttribute('data-spacing'), renderHTML: attrs => attrs.spacing ? { 'data-spacing': attrs.spacing, style: `line-height:${attrs.spacing}` } : {} },
        shade: { default: false, parseHTML: el => el.getAttribute('data-shade') === '1', renderHTML: attrs => attrs.shade ? { 'data-shade': '1', style: 'background:#e8f6f1' } : {} },
        border: { default: false, parseHTML: el => el.getAttribute('data-border') === '1', renderHTML: attrs => attrs.border ? { 'data-border': '1', style: 'border:1px solid #9bb9b3;padding:4px 7px' } : {} },
      } },
      { types: ['bulletList'], attributes: {
        listStyle: { default: 'bullet', parseHTML: el => el.getAttribute('data-list-style') || 'bullet', renderHTML: attrs => ({ 'data-list-style': attrs.listStyle || 'bullet' }) },
      } },
    ];
  },
});

export const ListBackspace = Extension.create({
  name: 'listBackspace',
  priority: 1000,
  addKeyboardShortcuts() {
    return { Backspace: () => {
      const instance = this.editor;
      const { empty, $from } = instance.state.selection;
      if (!empty || $from.parentOffset !== 0) return false;
      if (instance.isActive('listItem')) return instance.chain().liftListItem('listItem').updateAttributes('paragraph', { indent: 1 }).run();
      const indent = Number(instance.getAttributes('paragraph').indent || 0);
      return indent ? instance.chain().updateAttributes('paragraph', { indent: indent - 1 }).run() : false;
    } };
  },
});
