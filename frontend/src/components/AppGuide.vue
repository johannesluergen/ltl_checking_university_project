<template>
  <Dialog
    v-model:visible="visible"
    modal
    header="Guide"
    :style="{ width: '50vw', height: '80vh' }"
    appendTo="body"
  >
    <div class="markdown-wrapper">
      <div class="markdown-body" v-html="guideHtml"></div>
    </div>
  </Dialog>
</template>

<script setup>
import { defineProps, computed } from 'vue'
import Dialog from 'primevue/dialog'
import guideText from '@/assets/user_manual.md?raw'
// Resolve bundled image URLs for markdown references
const imageMap = import.meta.glob('/src/assets/images/*', {
  eager: true,
  as: 'url',
})

const props = defineProps({
  guideVisible: Boolean,
})

const emit = defineEmits(['update:guideVisible'])

const visible = computed({
  get: () => props.guideVisible,
  set: (value) => emit('update:guideVisible', value),
})

function renderMarkdown(md) {
  if (!md) return ''
  let html = md.replace(/\r\n/g, '\n')
  // headings
  html = html.replace(/^### (.*)$/gm, '<h3>$1</h3>')
  html = html.replace(/^## (.*)$/gm, '<h2>$1</h2>')
  html = html.replace(/^# (.*)$/gm, '<h1>$1</h1>')
  // bold / italic / inline code
  html = html.replace(new RegExp('\\*\\*(.+?)\\*\\*', 'g'), '<strong>$1</strong>')
  html = html.replace(new RegExp('\\*(.+?)\\*', 'g'), '<em>$1</em>')
  html = html.replace(/`([^`]+)`/g, '<code>$1</code>')
  // images with asset resolution
  html = html.replace(/!\[(.*?)\]\((.*?)\)/g, (_, alt, src) => {
    const cleaned = src.replace(/^\.?\//, '')
    const key = `/src/assets/${cleaned}`
    const resolved = imageMap[key] || src
    return `<img alt="${alt}" src="${resolved}" />`
  })
  // links
  html = html.replace(/\[(.+?)\]\((.+?)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1</a>')
  // line breaks and paragraphs
  html = html.replace(/\n{2,}/g, '</p><p>')
  html = `<p>${html.replace(/\n/g, '<br/>')}</p>`
  return html
}

const guideHtml = computed(() => renderMarkdown(guideText))
</script>

<style scoped>
.p-dialog-content {
  padding: 2rem;
  max-height: 60vh;
  overflow-y: auto;
}
.p-dialog-header {
  font-size: 1.25rem;
  font-weight: 600;
  color: #333;
  border-bottom: 1px solid #eee;
  padding: 1rem 2rem;
}

.markdown-wrapper {
  overflow-y: auto;
  max-height: 100%;
  padding-right: 0.5rem;
}
.markdown-body {
  font-size: 1rem;
  line-height: 1.6;
}
.markdown-wrapper :deep(img) {
  max-width: 100%;
  max-height: 525px;
  height: auto;
  width: auto;
  display: block;
  margin: 1rem 0;
  object-fit: contain;
}
.format-markdown a {
  color: #2563eb;
}
</style>
