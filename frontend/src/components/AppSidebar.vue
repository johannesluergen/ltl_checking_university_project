<template>
  <aside :class="{ is_expanded: is_expanded }">
    <div class="sidebar-header">
      <h2 v-if="is_expanded">Menu</h2>

      <div class="menu-toggle-wrap">
        <button class="menu-toggle" @click="ToggleMenu">
          <span class="material-icons" :class="{ rotated: is_expanded }">
            keyboard_double_arrow_right
          </span>
        </button>
      </div>
    </div>

    <nav class="menu-items">
      <!-- Example menu items -->
    </nav>
  </aside>
</template>

<script setup>
import { ref } from 'vue'

const is_expanded = ref(false)

const ToggleMenu = () => {
  is_expanded.value = !is_expanded.value
}
</script>

<style>
aside {
  display: flex;
  flex-direction: column;
  width: 60px;
  min-height: 100vh;
  padding: 1rem;
  background-color: #f4f4f4;
  color: #333;
  transition: width 0.3s ease;
  box-shadow: 2px 0 8px rgba(0, 0, 0, 0.1);
  border-radius: 0 8px 8px 0;
  overflow: hidden;
  position: fixed;
  top: 0;
  left: 0;
  height: 100vh;
  z-index: 1000;
}

aside.is_expanded {
  width: 250px;
}

.sidebar-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.menu-toggle-wrap {
  display: flex;
  align-items: center;
}

.menu-toggle {
  background: none;
  border: none;
  cursor: pointer;
  padding: 0.3rem;
  transition: transform 0.3s ease;
}

.menu-toggle:hover {
  background-color: rgba(0, 0, 0, 0.05);
  border-radius: 4px;
}

.material-icons {
  font-size: 24px;
  transition: transform 0.3s ease;
  color: black;
}

.material-icons.rotated {
  transform: rotate(180deg);
}
</style>
