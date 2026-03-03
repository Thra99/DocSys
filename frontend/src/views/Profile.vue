<template>
  <div class="profile-container">
    <el-card class="box-card" shadow="hover">
      <template #header>
        <div class="card-header">
          <h2>👤 个人控制台</h2>
          <el-button @click="router.push('/home')" icon="ArrowLeft">返回主页</el-button>
        </div>
      </template>

      <el-tabs v-model="activeTab" class="profile-tabs">
        <el-tab-pane label="账号设置" name="account">
          <el-form :model="form" label-width="100px" class="profile-form" v-loading="loading">
            <el-form-item label="用户名">
              <el-input v-model="form.username" disabled />
              <div class="tip">用户名作为登录凭证，不可修改。</div>
            </el-form-item>

            <el-form-item label="当前身份">
              <el-tag v-if="isSystemAdmin" type="danger" effect="dark">第一系统管理员(L5)</el-tag>
              <el-tag v-else type="success" effect="dark">L{{ currentLevel }} 成员</el-tag>
            </el-form-item>

            <el-form-item label="绑定邮箱">
              <el-input v-model="form.email" placeholder="输入新的邮箱地址" />
            </el-form-item>

            <el-divider>修改密码 (可选)</el-divider>

            <el-form-item label="原密码">
              <el-input v-model="form.old_password" type="password" show-password placeholder="不修改密码请留空" />
            </el-form-item>
            <el-form-item label="新密码">
              <el-input v-model="form.new_password" type="password" show-password placeholder="请输入新密码" />
            </el-form-item>

            <div class="form-footer">
              <el-button type="primary" size="large" @click="saveProfile" :loading="saving" icon="Check">
                保存修改
              </el-button>
            </div>
          </el-form>
        </el-tab-pane>

        <el-tab-pane label="危险区域" name="danger">
          <div class="danger-zone">
            <h3>永久注销账号</h3>
            <p>一旦您注销账号，您的个人资料将无法恢复。您创建的公开文档将会保留，但与您账号的绑定关系将被解除。</p>
            <el-alert 
              v-if="isSystemAdmin" 
              title="您是第一系统管理员，无法直接注销账号！请先前往【用户管理】将管理员身份转让给其他L5管理员。" 
              type="error" 
              show-icon 
              :closable="false"
              style="margin-bottom: 20px;"
            />
            <el-button 
              type="danger" 
              size="large" 
              icon="Warning" 
              :disabled="isSystemAdmin"
              @click="handleDeleteAccount"
            >
              彻底注销我的账号
            </el-button>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import request from '../utils/request';

const router = useRouter();
const activeTab = ref('account');
const loading = ref(false);
const saving = ref(false);

const isSystemAdmin = ref(localStorage.getItem('is_system_admin') === 'true');
const currentLevel = ref(Number(localStorage.getItem('level')) || 1);

const form = ref({
  username: '',
  email: '',
  old_password: '',
  new_password: ''
});

const loadProfile = async () => {
  loading.value = true;
  try {
    const res = await request.get('/user/');
    form.value.username = res.data.username;
    form.value.email = res.data.email || '';
  } catch (error) {
    ElMessage.error('加载个人信息失败');
  } finally {
    loading.value = false;
  }
};

const saveProfile = async () => {
  if ((form.value.old_password || form.value.new_password) && !(form.value.old_password && form.value.new_password)) {
    return ElMessage.warning('修改密码需同时填写原密码和新密码！');
  }

  saving.value = true;
  try {
    await request.put('/user/', {
      email: form.value.email,
      old_password: form.value.old_password,
      new_password: form.value.new_password
    });
    
    ElMessage.success('资料更新成功！');
    if (form.value.new_password) {
      ElMessage.info('密码已修改，请重新登录。');
      localStorage.clear();
      router.push('/login');
    } else {
      form.value.old_password = '';
      form.value.new_password = '';
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.error || '更新失败');
  } finally {
    saving.value = false;
  }
};

//   核心功能：注销账号
const handleDeleteAccount = () => {
  ElMessageBox.confirm(
    '确认要永久注销该账号吗？此操作不可逆，您的个人数据将被清空！', 
    '⚠️ 注销确认', 
    { type: 'error', confirmButtonText: '确认注销', cancelButtonText: '取消', confirmButtonClass: 'el-button--danger' }
  ).then(async () => {
    try {
      await request.delete('/user/');
      ElMessage.success('账号已彻底注销。再见！');
      localStorage.clear();
      router.push('/login');
    } catch (error: any) {
      ElMessage.error(error.response?.data?.error || '注销失败');
    }
  }).catch(() => {});
};

onMounted(() => {
  loadProfile();
});
</script>

<style scoped>
.profile-container {
  padding: 24px;
  max-width: 800px;
  margin: 0 auto;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.card-header h2 {
  margin: 0;
  color: #303133;
}
.profile-form {
  max-width: 500px;
  margin-top: 20px;
}
.tip {
  font-size: 12px;
  color: #909399;
  line-height: 1.2;
  margin-top: 4px;
}
.form-footer {
  margin-top: 30px;
}
.danger-zone {
  padding: 20px;
  border: 1px dashed #f56c6c;
  border-radius: 8px;
  background-color: #fef0f0;
  margin-top: 20px;
}
.danger-zone h3 {
  color: #f56c6c;
  margin-top: 0;
}
.danger-zone p {
  color: #606266;
  font-size: 14px;
  margin-bottom: 20px;
}
</style>