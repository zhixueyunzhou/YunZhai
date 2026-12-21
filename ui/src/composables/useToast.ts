import { ref } from 'vue'

const toastMessage = ref('')
let toastTimer: ReturnType<typeof setTimeout> | undefined

export function notify(message: string) {
  toastMessage.value = message
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toastMessage.value = ''
  }, 2800)
}

export function useToast() {
  return {
    toastMessage,
    notify,
  }
}

