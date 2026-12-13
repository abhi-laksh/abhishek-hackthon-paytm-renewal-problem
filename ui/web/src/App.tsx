import { ChatApp } from '@/components/chat/ChatApp'
import ClassicView from '@/components/ClassicView'

// The chat is the default screen; the old multi-panel view stays at /#classic.
export default function App() {
  return window.location.hash === '#classic' ? <ClassicView /> : <ChatApp />
}
