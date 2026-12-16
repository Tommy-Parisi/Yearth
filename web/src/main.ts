import { mount } from 'svelte'
import './app.css'
import App from './App.svelte'

const target = document.getElementById('app')!
target.replaceChildren() // drop the pre-render text in index.html; the game takes over

const app = mount(App, {
  target,
})

export default app
