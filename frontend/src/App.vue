<!-- src/App.vue -->
<template>
  <AppHeader />
  <router-view />
  <!--<SwitchButton />-->
</template>

<script setup>
import AppHeader from '@/components/AppHeader.vue'
//import SwitchButton from '@/components/SwitchButton.vue'
</script>

<style>
body {
  margin: 0;
}
</style>
