<!-- Just for development to switch pages-->
<template>
  <div class="switch">
    <Button label="Switch page" @click="switchPage" />
  </div>
</template>

<script setup>
import { useRouter } from 'vue-router'
import Button from 'primevue/button'
const router = useRouter()

const switchPage = () => {
  if (router.currentRoute.value.path === '/') {
    router.push('/app')
  } else {
    router.push('/')
  }
}
</script>

<style scoped>
Button {
  position: fixed;
  bottom: 20px;
  right: 20px;
  height: 70px;
  width: 70px;
  z-index: 1001;
  color: black;
  background-color: rgba(0, 0, 0, 0.5);
  border-radius: 8px;
}
</style>
