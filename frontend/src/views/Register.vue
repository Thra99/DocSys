<template>
  <div class="auth-container">
    <el-card class="auth-card glass-card">
      <template #header>
        <h2 class="title">注册 DocSys</h2>
        <p class="subtitle">创建账号，默认拥有 L1 公开访问权限</p>
      </template>
      <el-form :model="form" @keyup.enter="handleRegister">
        <el-form-item>
          <el-input v-model="form.username" placeholder="设置用户名" prefix-icon="User" size="large" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.email" placeholder="输入邮箱地址" prefix-icon="Message" size="large" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.password" type="password" placeholder="设置密码" prefix-icon="Lock" show-password size="large" />
        </el-form-item>
        <el-button type="success" size="large" class="submit-btn" @click="handleRegister" :loading="loading">
          注 册 账 号
        </el-button>
        <div class="links">
          <el-link type="info" :underline="false" @click="$router.push('/login')">已有账号？返回登录</el-link>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import request from '../utils/request';

const router = useRouter();
const form = ref({ username: '', email: '', password: '' });
const loading = ref(false);


const handleRegister = async () => {
  try {
    await request.post('/register/', form.value);
    ElMessage.success('注册成功，请登录');
    router.push('/login');
    setTimeout(() => router.push('/login'), 1500);
  } catch (error: any) {
    ElMessage.error(error.response?.data?.error || '注册失败');
  }
};
</script>

<style scoped>
/* 复用 Login 的样式 */
.auth-container {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100vh;
  background: linear-gradient(135deg, #fdfbfb 0%, #ebedee 100%);
}
.auth-card {
  width: 420px;
}
.title { text-align: center; margin: 0; color: #2c3e50; font-weight: 600; font-size: 24px; }
.subtitle { text-align: center; color: #909399; font-size: 14px; margin: 8px 0 0 0; }
.submit-btn { width: 100%; margin-top: 10px; border-radius: 8px; font-size: 16px; letter-spacing: 2px; }
.links { margin-top: 15px; text-align: right; }
</style>