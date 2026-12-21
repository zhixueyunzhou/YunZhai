import { onBeforeUnmount, ref } from 'vue'

import { notify } from './useToast'

export function useClipboard() {
  const copiedTarget = ref('')
  let copyTimer: ReturnType<typeof setTimeout> | undefined

  async function copy(text: string, target: string, message: string) {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text)
      } else {
        const textarea = document.createElement('textarea')
        textarea.value = text
        textarea.style.position = 'fixed'
        textarea.style.opacity = '0'
        document.body.appendChild(textarea)
        textarea.select()
        document.execCommand('copy')
        textarea.remove()
      }
    } catch {
      // 剪贴板不可用时仍给出界面反馈。
    }

    copiedTarget.value = target
    notify(message)
    if (copyTimer) clearTimeout(copyTimer)
    copyTimer = setTimeout(() => {
      copiedTarget.value = ''
    }, 1800)
  }

  onBeforeUnmount(() => {
    if (copyTimer) clearTimeout(copyTimer)
  })

  return {
    copiedTarget,
    copy,
  }
}

