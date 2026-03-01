<template>
  <div class="auth-container">
    <el-card class="auth-card glass-card">
      <template #header>
        <h2 class="title">DocSys 企业知识库</h2>
        <p class="subtitle">登录以访问您的专属空间</p>
      </template>
      <el-form :model="form" @keyup.enter="handleLogin">
        <el-form-item>
          <el-input v-model="form.username" placeholder="请输入用户名" prefix-icon="User" size="large" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="form.password" type="password" placeholder="请输入密码" prefix-icon="Lock" show-password size="large" />
        </el-form-item>
        <el-button type="primary" size="large" class="submit-btn" @click="handleLogin" :loading="loading">
          登 录
        </el-button>
        <div class="links">
          <el-link type="info" :underline="false" @click="resetDialogVisible = true">忘记密码？</el-link>
          <el-link type="primary" :underline="false" @click="$router.push('/register')">没有账号？点击注册</el-link>
        </div>
      </el-form>
    </el-card>

    <el-dialog v-model="resetDialogVisible" title="找回密码" width="400px">
      <el-form :model="resetForm" label-width="0">
        <el-form-item>
          <el-input v-model="resetForm.email" placeholder="请输入绑定的邮箱地址" prefix-icon="Message" />
        </el-form-item>
        <el-form-item>
          <div style="display: flex; gap: 10px; width: 100%;">
            <el-input v-model="resetForm.code" placeholder="6位验证码" style="flex: 1;" />
            <el-button type="primary" :disabled="countdown > 0" @click="sendCode" :loading="sendingCode">
              {{ countdown > 0 ? `${countdown}s 后重发` : '获取验证码' }}
            </el-button>
          </div>
        </el-form-item>
        <el-form-item>
          <el-input v-model="resetForm.new_password" type="password" placeholder="请输入新密码" prefix-icon="Key" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="resetDialogVisible = false">取消</el-button>
          <el-button type="primary" @click="handleResetPassword" :loading="resetting">确认重置</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onBeforeUnmount } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage } from 'element-plus';
import request from '../utils/request';

const router = useRouter();

// 登录相关
const form = ref({ username: '', password: '' });
const loading = ref(false);

const handleLogin = async () => {
  if (!form.value.username || !form.value.password) {
    ElMessage.warning('请填写用户名和密码');
    return;
  }
  loading.value = true;
  try {
    const res = await request.post('/login/', form.value);
    
    // 1. 保存 Token
    localStorage.setItem('token', res.data.token);
    
    // 2. 【修复】保存用户名和机密等级到缓存中
    // 假设你的后端返回了这些字段，如果没有返回，请确保后端在登录接口加上 user_level 等级信息
    localStorage.setItem('username', res.data.username || form.value.username);
    localStorage.setItem('level', res.data.level || 1); 
    // 在你的登录成功逻辑中加上这行：
localStorage.setItem('is_system_admin', res.data.is_system_admin);
    

    ElMessage.success('登录成功，欢迎回来！');
    router.push('/home');
  } catch (error) {
    ElMessage.error('登录失败，请检查账号密码是否正确');
  } finally {
    loading.value = false;
  }
};

// 重置密码相关
const resetDialogVisible = ref(false);
const resetForm = ref({ email: '', code: '', new_password: '' });
const countdown = ref(0);
const sendingCode = ref(false);
const resetting = ref(false);
let timer: ReturnType<typeof setInterval> | null = null;

// 发送验证码
const sendCode = async () => {
  if (!resetForm.value.email) {
    return ElMessage.warning('请先输入邮箱地址');
  }
  sendingCode.value = true;
  try {
    await request.post('/send-code/', { email: resetForm.value.email });
    ElMessage.success('验证码已发送至您的邮箱');
    // 开启 60 秒倒计时
    countdown.value = 60;
    timer = setInterval(() => {
      countdown.value--;
      if (countdown.value <= 0 && timer) clearInterval(timer);
    }, 1000);
  } catch (error: any) {
    ElMessage.error(error.response?.data?.error || '发送失败，可能是邮箱未绑定账号');
  } finally {
    sendingCode.value = false;
  }
};

// 提交重置密码
const handleResetPassword = async () => {
  if (!resetForm.value.email || !resetForm.value.code || !resetForm.value.new_password) {
    return ElMessage.warning('请将信息填写完整');
  }
  resetting.value = true;
  try {
    await request.post('/reset-password/', resetForm.value);
    ElMessage.success('密码重置成功！请使用新密码登录');
    resetDialogVisible.value = false;
    resetForm.value = { email: '', code: '', new_password: '' }; // 清空表单
  } catch (error: any) {
    ElMessage.error(error.response?.data?.error || '重置失败');
  } finally {
    resetting.value = false;
  }
};

onBeforeUnmount(() => {
  if (timer) clearInterval(timer);
});
</script>

<style scoped>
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
.title {
  text-align: center;
  margin: 0;
  color: #2c3e50;
  font-weight: 600;
  font-size: 24px;
}
.subtitle {
  text-align: center;
  color: #909399;
  font-size: 14px;
  margin: 8px 0 0 0;
}
.submit-btn {
  width: 100%;
  margin-top: 10px;
  border-radius: 8px;
  font-size: 16px;
  letter-spacing: 2px;
}
.links {
  margin-top: 15px;
  display: flex;
  justify-content: space-between;
}
</style>