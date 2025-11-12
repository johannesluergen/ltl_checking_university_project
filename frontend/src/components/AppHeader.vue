<template>
  <div class="header">
    <div class="header-title">LTL Checking</div>
  </div>
</template>
<script setup>
// using <script setup> — no component options needed
</script>
<style scoped>
.header {
  width: 100%;
  background: linear-gradient(90deg, #000000, #1a1a1a);
  padding: 26px 40px;
  display: flex;
  justify-content: flex-end;
  align-items: center;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
  position: sticky;
  z-index: 500;
}

.header-title {
  font-size: 32px;
  font-weight: 700;
  color: white;
  letter-spacing: 0.5px;
}
</style>
