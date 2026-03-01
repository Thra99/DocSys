<template>
  <div class="management-container">
    <el-card class="box-card" shadow="hover">
      <template #header>
        <div class="card-header">
          <h2>👥 用户与权限管理</h2>
          <el-button @click="router.push('/home')" icon="ArrowLeft">返回主页</el-button>
        </div>
      </template>

      <el-table :data="users" v-loading="loading" border stripe style="width: 100%">
        <el-table-column prop="id" label="ID" width="80" align="center" />
        <el-table-column prop="username" label="用户名" min-width="150" />
        <el-table-column prop="email" label="邮箱" min-width="200" />
        
        <el-table-column label="身份等级" width="150" align="center">
          <template #default="scope">
            <el-tag v-if="scope.row.is_system_admin" type="danger" effect="dark">第一系统管理员(L5)</el-tag>
            <el-tag v-else :type="getLevelTagType(scope.row.level)">
              L{{ scope.row.level }} {{ getLevelName(scope.row.level) }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column label="操作" width="280" align="center" fixed="right">
          <template #default="scope">
            <el-button 
              type="primary" 
              link 
              icon="Edit" 
              :disabled="scope.row.id === currentUserId || (!isSystemAdmin && scope.row.level >= currentUserLevel)"
              @click="openEditDialog(scope.row)"
            >
              调级
            </el-button>

            <el-button 
              type="danger" 
              link 
              icon="Delete" 
              :disabled="scope.row.id === currentUserId || (!isSystemAdmin && scope.row.level >= currentUserLevel) || scope.row.is_system_admin"
              @click="deleteUser(scope.row)"
            >
              移除
            </el-button>

            <el-button 
              v-if="isSystemAdmin" 
              type="warning" 
              link 
              icon="Star"
              :disabled="scope.row.id === currentUserId" 
              @click="transferAdmin(scope.row)"
            >
              移交管理员
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" title="调整用户等级" width="400px">
      <el-form label-position="top">
        <el-form-item :label="`为 ${editForm.username} 设置新等级:`">
          <el-select v-model="editForm.level" style="width: 100%">
            <el-option label="L1 访客 (只读)" :value="1" />
            <el-option label="L2 内部员工 (基础读写)" :value="2" />
            <el-option label="L3 部门主管 (跨部门管理)" :value="3" :disabled="!isSystemAdmin && currentUserLevel < 3" />
            <el-option label="L4 高管 (核心机密)" :value="4" :disabled="!isSystemAdmin && currentUserLevel < 4" />
            <el-option label="L5 管理员 (私有文档)" :value="5" :disabled="!isSystemAdmin" />
          </el-select>
        </el-form-item>
        <p class="warning-text" v-if="!isSystemAdmin">注意：您不能将成员提拔至高于或等于自己的等级。</p>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitLevelChange" :loading="saving">确认修改</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus';
import request from '../utils/request';

const router = useRouter();
const loading = ref(false);
const saving = ref(false);
const users = ref<any[]>([]);

// 当前用户信息
const currentUserId = ref(Number(localStorage.getItem('userId')) || 0);
const currentUserLevel = ref(Number(localStorage.getItem('level')) || 1);
const isSystemAdmin = ref(localStorage.getItem('is_system_admin') === 'true');

const dialogVisible = ref(false);
const editForm = ref({ id: 0, username: '', level: 1 });

const getLevelName = (level: number) => {
  const map: Record<number, string> = { 1: '访客', 2: '员工', 3: '主管', 4: '高管', 5: '管理员' };
  return map[level] || '未知';
};

const getLevelTagType = (level: number) => {
  if (level >= 4) return 'warning';
  if (level === 3) return 'success';
  if (level === 2) return '';
  return 'info';
};

const fetchUsers = async () => {
  if (currentUserLevel.value <= 2) {
    ElMessage.error('权限不足，仅L3及以上可访问');
    router.push('/home');
    return;
  }
  loading.value = true;
  try {
    const res = await request.get('/manage/users/');
    users.value = res.data;
  } catch (error: any) {
    ElMessage.error(error.response?.data?.error || '无法加载用户列表');
  } finally {
    loading.value = false;
  }
};

const openEditDialog = (user: any) => {
  editForm.value = { id: user.id, username: user.username, level: user.level };
  dialogVisible.value = true;
};

const submitLevelChange = async () => {
  saving.value = true;
  try {
    await request.put(`/manage/users/${editForm.value.id}/`, { level: editForm.value.level });
    ElMessage.success('用户等级更新成功');
    dialogVisible.value = false;
    fetchUsers();
  } catch (error: any) {
    ElMessage.error(error.response?.data?.error || '修改失败');
  } finally {
    saving.value = false;
  }
};

const deleteUser = (user: any) => {
  ElMessageBox.confirm(`确定要永久移除用户 "${user.username}" 吗？此操作不可逆！`, '危险警告', {
    type: 'error',
    confirmButtonClass: 'el-button--danger'
  }).then(async () => {
    try {
      await request.delete(`/manage/users/${user.id}/`);
      ElMessage.success('用户已移除');
      fetchUsers();
    } catch (error: any) {
      ElMessage.error(error.response?.data?.error || '删除失败');
    }
  }).catch(() => {});
};

// 🚀 核心功能：移交管理员
const transferAdmin = (user: any) => {
  ElMessageBox.confirm(
    `高危操作：确定要将【系统最高控制权】移交给 ${user.username} 吗？\n移交后您将变回普通L5管理员，且无法撤销！`, 
    '👑 移交第一系统管理员', 
    { type: 'warning', confirmButtonText: '确认移交', cancelButtonText: '我再想想' }
  ).then(async () => {
    try {
      await request.post('/manage/transfer-admin/', { target_user_id: user.id });
      ElMessage.success('管理员身份转让成功，系统将安全登出以刷新权限。');
      setTimeout(() => {
        localStorage.clear();
        router.push('/login');
      }, 1500);
    } catch (error: any) {
      ElMessage.error(error.response?.data?.error || '转让失败');
    }
  }).catch(() => {});
};

onMounted(() => {
  fetchUsers();
});
</script>

<style scoped>
.management-container {
  padding: 24px;
  max-width: 1200px;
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
.warning-text {
  font-size: 12px;
  color: #e6a23c;
  margin-top: 10px;
}
</style>