<!-- src/App.vue -->
<template>
    <Header />     
    <router-view />
    <SwitchButton />
</template>

<script setup>
import Header from '@/components/Header.vue'
import SwitchButton from '@/components/SwitchButton.vue'
</script>

<style scoped>
body{
  margin: 0;
}
</style>