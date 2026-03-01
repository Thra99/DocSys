<template>
  <div class="editor-container">
    <header class="editor-header">
      <div class="header-left">
        <el-button class="back-btn" :icon="ArrowLeft" circle @click="goBack" title="返回" />
        <el-input 
          v-model="doc.title" 
          placeholder="给这篇绝世好文起个标题吧..." 
          class="title-input"
          :disabled="userLevel === 1"
        />
        <el-tag v-if="userLevel === 1" type="danger" effect="dark" style="margin-left: 10px;">访客只读模式</el-tag>
      </div>

      <div class="header-right">
        <div class="status-indicator" v-if="userLevel > 1">
          <span class="status-dot" :class="statusClass"></span>
          <span class="save-status" :class="statusClass">{{ saveStatus }}</span>
        </div>
        
        <el-select v-if="userLevel > 1" v-model="doc.visibility_level" class="glass-select" style="width: 110px;">
          <template #prefix><el-icon><Lock /></el-icon></template>
          <el-option label="L1 公开" :value="1" />
          <el-option label="L2 内部" :value="2" />
          <el-option label="L3 机密" :value="3" />
          <el-option label="L4 绝密" :value="4" />
          <el-option label="L5 私有" :value="5" />
        </el-select>

        <el-dropdown v-if="userLevel > 1" @command="handleMoreCommand" trigger="click" class="more-dropdown">
          <el-button class="glass-btn icon-only-btn" :icon="MoreFilled" title="更多操作" />
          <template #dropdown>
            <el-dropdown-menu class="modern-dropdown-menu">
              <el-dropdown-item command="history" :icon="Clock" :disabled="isNewDoc">
                版本历史回滚
              </el-dropdown-item>
              
              <el-dropdown-item command="export_md" :icon="Download" divided>下载 Markdown 源文件</el-dropdown-item>
              <el-dropdown-item command="export_pdf" :icon="Document">导出为 PDF 文档</el-dropdown-item>
              <el-dropdown-item command="export_word" :icon="Document">导出为 Word 文档</el-dropdown-item>
              <el-dropdown-item command="export_html" :icon="Monitor">导出为 HTML 网页</el-dropdown-item>

              <el-dropdown-item command="delete" :icon="Delete" divided class="danger-item" :disabled="isNewDoc">
                永久删除文档
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>

        <el-button v-if="userLevel > 1" type="primary" :icon="Check" :loading="saving" class="save-btn" @click="saveDocument">
          保存
        </el-button>
      </div>
    </header>

    <main class="editor-main" v-loading="loading">
      <v-md-editor 
        v-model="doc.content" 
        height="100%"
        @change="triggerAutoSave"
        @save="saveDocument"
        id="markdown-editor"
        :mode="userLevel === 1 ? 'preview' : 'editable'"
      ></v-md-editor>
    </main>

    <el-drawer v-model="historyDrawer" title="文档版本历史" size="350px">
      <div v-loading="loadingHistory">
        <el-timeline style="padding-left: 10px;">
          <el-timeline-item v-for="ver in versions" :key="ver.id" :timestamp="new Date(ver.created_at).toLocaleString()" placement="top" type="primary">
            <el-card class="history-card" shadow="hover">
              <h4>{{ ver.title }}</h4><p>修改人: {{ ver.editor_name || '未知' }}</p>
              <el-button type="primary" link size="small" @click="revertToVersion(ver.id)">恢复到此版本</el-button>
            </el-card>
          </el-timeline-item>
        </el-timeline>
        <el-empty v-if="versions.length === 0" description="暂无历史版本，试着修改并保存几次吧" />
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed, onMounted, onBeforeUnmount } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus'; 
import request from '../utils/request';
import html2pdf from 'html2pdf.js';
// 🚀 引入了更多的图标以支持聚合菜单
import { Lock, Download, Clock, Delete, Check, ArrowLeft, MoreFilled, Document, Monitor } from '@element-plus/icons-vue';

const route = useRoute();
const router = useRouter();

const userLevel = ref(Number(localStorage.getItem('level')) || 1);
const paramId = Array.isArray(route.params.id) ? route.params.id[0] : route.params.id;
const isNewDoc = ref(paramId === 'new');
const currentDocId = ref(paramId);
const initialFolderId = route.query.folder ? Number(route.query.folder) : null;

const loading = ref(false);
const saving = ref(false);
const saveStatus = ref('已加载');
const isReadyToSave = ref(false); 

const doc = ref({ title: '', content: '', visibility_level: 5 });
let autoSaveTimer: ReturnType<typeof setTimeout> | null = null;

const statusClass = computed(() => {
  if (saveStatus.value === '已保存') return 'is-saved';
  if (saveStatus.value === '保存中...') return 'is-saving';
  return 'is-unsaved';
});

const loadDocument = async () => {
  if (isNewDoc.value) {
    if (userLevel.value === 1) {
        ElMessage.error('L1访客无权新建文档！');
        router.push('/home');
        return;
    }
    saveStatus.value = '未保存';
    setTimeout(() => { isReadyToSave.value = true; }, 500);
    return;
  }
  loading.value = true;
  try {
    const res = await request.get(`/documents/${currentDocId.value}/`);
    // 🚀 安全回退逻辑：如果后端返回了 null 的 visibility_level，强制给个默认值 1，防止 Element Plus 报错
    doc.value = {
      ...res.data,
      visibility_level: res.data.visibility_level ?? 1 
    };
    saveStatus.value = '已保存';
    setTimeout(() => { isReadyToSave.value = true; }, 500);
  } catch (err: any) {
    ElMessage.error('无法加载文档，可能已被删除或无权限');
    router.push('/home');
  } finally {
    loading.value = false;
  }
};

const saveDocument = async () => {
  if (!isReadyToSave.value || userLevel.value === 1) return; 
  saving.value = true;
  saveStatus.value = '保存中...';
  try {
    const payload = { ...doc.value, ...(isNewDoc.value ? { folder: initialFolderId } : {}) };
    if (isNewDoc.value) {
      const res = await request.post('/documents/', payload);
      currentDocId.value = res.data.id.toString();
      isNewDoc.value = false; 
      router.replace({ params: { id: currentDocId.value }, query: route.query });
    } else {
      await request.patch(`/documents/${currentDocId.value}/`, payload);
    }
    saveStatus.value = '已保存';
  } catch (err: any) { saveStatus.value = '保存失败'; } finally { saving.value = false; }
};

const triggerAutoSave = () => {
  if (!isReadyToSave.value || userLevel.value === 1) return; 
  saveStatus.value = '未保存';
  if (autoSaveTimer) clearTimeout(autoSaveTimer);
  autoSaveTimer = setTimeout(() => { saveDocument(); }, 2000);
};

watch(doc, () => { triggerAutoSave(); }, { deep: true });

// 🚀 核心调度中心：处理右上角“...”菜单的所有点击事件
const handleMoreCommand = (command: string) => {
  if (command === 'history') {
    openHistoryDrawer();
  } else if (command === 'delete') {
    deleteDocument();
  } else if (command.startsWith('export_')) {
    const format = command.replace('export_', ''); // 提取后缀: md, pdf, word, html
    handleExport(format);
  }
};

const getEditorHtml = () => {
  const previewDom = document.querySelector('.github-markdown-body') || document.querySelector('.v-md-editor-preview');
  return previewDom ? previewDom.innerHTML : '<p>无内容</p>';
};

const handleExport = (command: string) => {
  const title = doc.value.title || '无标题文档';
  
  // 🚀 新增原生 Markdown 文件下载功能
  if (command === 'md') {
    const blob = new Blob([doc.value.content], { type: 'text/markdown;charset=utf-8' });
    downloadBlob(blob, `${title}.md`);
    ElMessage.success('Markdown 源文件导出成功');
    return;
  }

  const htmlContent = getEditorHtml();
  const printStyle = `<style>body{font-family:sans-serif;line-height:1.6;padding:40px;color:#333;}table{border-collapse:collapse;width:100%;margin:20px 0;}table,th,td{border:1px solid #ddd;padding:8px;}img{max-width:100%;}pre,code{background-color:#f8f9fa;padding:5px;border-radius:4px;}</style>`;
  
  if (command === 'html') {
    const blob = new Blob([`<!DOCTYPE html><html><head><meta charset="utf-8"><title>${title}</title>${printStyle}</head><body><h1>${title}</h1>${htmlContent}</body></html>`], { type: 'text/html' });
    downloadBlob(blob, `${title}.html`);
  } else if (command === 'word') {
    const blob = new Blob([`<html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word' xmlns='http://www.w3.org/TR/REC-html40'><head><meta charset='utf-8'><title>${title}</title>${printStyle}</head><body><h1>${title}</h1>${htmlContent}</body></html>`], { type: 'application/msword' });
    downloadBlob(blob, `${title}.doc`);
  } else if (command === 'pdf') {
    const pdfDiv = document.createElement('div');
    pdfDiv.innerHTML = `<h1>${title}</h1>` + htmlContent;
    html2pdf().set({ margin: 10, filename: `${title}.pdf`, image: { type: 'jpeg', quality: 0.98 }, html2canvas: { scale: 2 }, jsPDF: { unit: 'mm', format: 'a4', orientation: 'portrait' } }).from(pdfDiv).save();
  }
};

const downloadBlob = (blob: Blob, filename: string) => {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename; a.click();
  window.URL.revokeObjectURL(url);
};

const historyDrawer = ref(false);
const loadingHistory = ref(false);
const versions = ref<any[]>([]);

const openHistoryDrawer = async () => {
  historyDrawer.value = true; 
  loadingHistory.value = true;
  try {
    const res = await request.get(`/documents/${currentDocId.value}/versions/`);
    versions.value = res.data;
  } catch (error) { 
    ElMessage.error('无法加载历史记录，请检查网络或后端配置'); 
  } finally { 
    loadingHistory.value = false; 
  }
};

const revertToVersion = (versionId: number) => {
  ElMessageBox.confirm('确定要恢复到此版本吗？当前未保存的更改将会被覆盖。', '恢复版本', { type: 'warning' })
  .then(async () => {
    try {
      const res = await request.get(`/versions/${versionId}/`);
      doc.value.title = res.data.title; 
      doc.value.content = res.data.content;
      historyDrawer.value = false; 
      saveStatus.value = '未保存';
      ElMessage.success('已恢复到选定版本，系统将自动保存！');
    } catch (error) { ElMessage.error('恢复失败'); }
  }).catch(() => {});
};

const deleteDocument = () => {
  ElMessageBox.confirm('确定要永久删除这篇文档吗？此操作无法恢复！', '🚨 删除警告', { 
    type: 'error',
    confirmButtonText: '确认删除',
    cancelButtonText: '取消',
    confirmButtonClass: 'el-button--danger'
  })
  .then(async () => {
    await request.delete(`/documents/${currentDocId.value}/`);
    ElMessage.success('文档已删除'); 
    router.push('/home'); 
  }).catch(() => {});
};

const goBack = () => {
  if (saveStatus.value === '未保存' && userLevel.value > 1) saveDocument().then(() => router.push('/home'));
  else router.push('/home');
};

onBeforeUnmount(() => {
  if (autoSaveTimer) clearTimeout(autoSaveTimer);
  if (saveStatus.value === '未保存' && userLevel.value > 1) saveDocument();
});

onMounted(loadDocument);
</script>

<style scoped>
.editor-container { height: 100vh; display: flex; flex-direction: column; background-color: #f2f5f8; }
/* 现代化头部，增加模糊毛玻璃效果 */
.editor-header { 
  background-color: rgba(255, 255, 255, 0.95); 
  backdrop-filter: blur(12px); 
  border-bottom: 1px solid rgba(0,0,0,0.06); 
  display: flex; justify-content: space-between; align-items: center; 
  padding: 0 24px; height: 60px; z-index: 10; 
}
.header-left, .header-right { display: flex; align-items: center; gap: 12px; }
.header-left { flex: 1; }
.back-btn { border: none; background: #f0f2f5; color: #606266; transition: all 0.3s ease; }
.back-btn:hover { background: #e4e7ed; transform: translateX(-2px); }
.title-input { width: 450px; }
:deep(.title-input .el-input__wrapper) { box-shadow: none !important; background: transparent; padding: 0; font-size: 20px; font-weight: 600; color: #2c3e50; transition: all 0.3s; }
:deep(.title-input .el-input__inner::placeholder) { color: #c0c4cc; font-weight: normal; }
:deep(.title-input .el-input__wrapper:hover), :deep(.title-input .el-input__wrapper.is-focus) { box-shadow: 0 2px 0 0 #409eff !important; border-radius: 0; }

/* 状态指示器 */
.status-indicator { display: flex; align-items: center; gap: 6px; margin-right: 12px; padding: 4px 12px; border-radius: 20px; background: #f8f9fa; }
.status-dot { width: 8px; height: 8px; border-radius: 50%; transition: background-color 0.3s; }
.status-dot.is-saved { background-color: #67c23a; box-shadow: 0 0 5px #67c23a80; }
.status-dot.is-saving { background-color: #e6a23c; animation: pulse 1s infinite; }
.status-dot.is-unsaved { background-color: #f56c6c; }
@keyframes pulse { 0% { transform: scale(0.95); opacity: 0.5; } 50% { transform: scale(1.2); opacity: 1; } 100% { transform: scale(0.95); opacity: 0.5; } }
.save-status { font-size: 13px; font-weight: 500; }
.save-status.is-saved { color: #67c23a; }
.save-status.is-saving { color: #e6a23c; }
.save-status.is-unsaved { color: #f56c6c; }

/* 玻璃态通用按钮 */
.glass-btn { border-radius: 6px; border: 1px solid rgba(0,0,0,0.08); background: white; transition: all 0.2s; }
.glass-btn:hover { box-shadow: 0 4px 12px rgba(0,0,0,0.06); background-color: #f9fafc; }
.icon-only-btn { width: 32px; height: 32px; padding: 0; display: flex; justify-content: center; align-items: center; border-radius: 50%; }

/* 保存按钮加强 */
.save-btn { border-radius: 6px; padding: 0 20px; font-weight: bold; }

/* 现代化下拉菜单自定义 */
.modern-dropdown-menu { min-width: 180px; border-radius: 8px; padding: 8px 0; }
.danger-item { color: #F56C6C !important; }
.danger-item:hover { background-color: #fef0f0 !important; color: #F56C6C !important; }

/* 编辑器主体与历史卡片 */
.editor-main { flex: 1; padding: 0; overflow: hidden; height: calc(100vh - 60px); }
.history-card { border-radius: 8px; border: none; background: #f8f9fa; }
.history-card h4 { margin: 0 0 8px 0; color: #303133; }
.history-card p { margin: 0 0 10px 0; font-size: 12px; color: #909399; }
</style>