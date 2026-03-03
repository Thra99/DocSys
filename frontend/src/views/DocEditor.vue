<template>
  <div class="editor-layout">
    <header class="editor-header">
      <div class="header-left">
        <el-button class="back-btn" :icon="ArrowLeft" circle @click="goBack" title="返回" />
        <el-input 
          v-model="doc.title" 
          placeholder="给这篇绝世好文起个标题吧..." 
          class="title-input"
          :disabled="userLevel === 1"
        />
        <el-tag v-if="userLevel === 1" type="danger" effect="dark" style="margin-left: 10px;">访客只读</el-tag>
      </div>

      <div class="header-right">
        <div class="status-indicator" v-if="userLevel > 1">
          <span class="status-dot" :class="statusClass"></span>
          <span class="save-status" :class="statusClass">{{ saveStatus }}</span>
        </div>
        
        <el-select v-if="userLevel > 1" v-model="doc.visibility_level" class="glass-select" style="width: 105px;">
          <template #prefix><el-icon><Lock /></el-icon></template>
          <el-option label="L1 公开" :value="1" />
          <el-option label="L2 内部" :value="2" />
          <el-option label="L3 机密" :value="3" />
          <el-option label="L4 绝密" :value="4" />
          <el-option label="L5 私有" :value="5" />
        </el-select>

        <div class="action-group" v-if="!isNewDoc">
          <el-dropdown @command="changeTheme" trigger="click">
            <el-button class="glass-btn icon-only-btn" :icon="Brush" title="阅读背景" />
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="#FFFFFF">极简白 (默认)</el-dropdown-item>
                <el-dropdown-item command="#F2FBF7">护眼绿 </el-dropdown-item>
                <el-dropdown-item command="#FAF9DE">羊皮纸 </el-dropdown-item>
                <el-dropdown-item command="#F4F8FC">宁静蓝 </el-dropdown-item>
                <el-dropdown-item command="#FFF5F5">樱花粉 </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>

          <el-button class="glass-btn icon-only-btn" :icon="isFavorited ? StarFilled : Star" :class="{'is-active-star': isFavorited}" title="收藏文档" @click="toggleFavorite" />
          <el-button class="glass-btn icon-only-btn" :icon="Share" title="分享链接" @click="generateShare" />
          <el-button class="glass-btn icon-only-btn" :icon="ChatDotRound" title="文档评论" @click="commentDrawer = true" />
        </div>

        <el-dropdown v-if="userLevel > 1" @command="handleMoreCommand" trigger="click">
          <el-button class="glass-btn icon-only-btn" :icon="MoreFilled" title="更多操作" />
          <template #dropdown>
            <el-dropdown-menu class="modern-dropdown-menu">
              <el-dropdown-item command="history" :icon="Clock" :disabled="isNewDoc">版本历史回滚</el-dropdown-item>
              <el-dropdown-item command="export_md" :icon="Download" divided>下载 Markdown</el-dropdown-item>
              <el-dropdown-item command="export_pdf" :icon="Document">导出为 PDF</el-dropdown-item>
              <el-dropdown-item command="export_word" :icon="Document">导出为 Word</el-dropdown-item>
              <el-dropdown-item command="delete" :icon="Delete" divided class="danger-item" :disabled="isNewDoc">永久删除文档</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>

        <el-button v-if="userLevel > 1" type="primary" :icon="Check" :loading="saving" class="save-btn" @click="saveDocument">保存</el-button>
      </div>
    </header>

    <main class="editor-main" v-loading="loading">
      <div class="editor-content-wrapper">
        <div class="paper-container" :style="{ backgroundColor: currentTheme }">
          
          <div class="tag-section" v-if="userLevel > 1 || doc.tags.length > 0">
            <el-icon class="tag-icon"><PriceTag /></el-icon>
            <el-tag
              v-for="tag in doc.tags"
              :key="tag"
              :closable="userLevel > 1"
              @close="handleCloseTag(tag)"
              class="doc-tag"
              size="small"
            >
              {{ tag }}
            </el-tag>
            <template v-if="userLevel > 1">
              <el-input
                v-if="tagInputVisible"
                ref="TagInputRef"
                v-model="tagInputValue"
                class="tag-input"
                size="small"
                @keyup.enter="handleTagInputConfirm"
                @blur="handleTagInputConfirm"
              />
              <el-button v-else class="button-new-tag" size="small" @click="showTagInput">
                + 标签
              </el-button>
            </template>
          </div>

          <v-md-editor 
            ref="editorInstance"
            v-model="doc.content" 
            class="yuque-editor"
            @change="handleEditorChange"
            @save="saveDocument"
            id="markdown-editor"
            :mode="userLevel === 1 ? 'preview' : 'editable'"
          ></v-md-editor>
        </div>

        <aside class="toc-sidebar" v-if="titles.length > 0">
          <div class="toc-header">
            <el-icon><Expand /></el-icon>
            <span>目录大纲</span>
          </div>
          <el-scrollbar>
            <div class="toc-list">
              <div 
                v-for="(anchor, index) in titles" 
                :key="index" 
                :class="['toc-item', `toc-level-${anchor.level}`]"
                @click="scrollToTitle(anchor.lineIndex)"
              >
                {{ anchor.title }}
              </div>
            </div>
          </el-scrollbar>
        </aside>
      </div>
    </main>

    <el-drawer v-model="commentDrawer" title="文档评论讨论" size="350px">
      <div class="comment-container" v-loading="loadingComments">
        <div class="comment-list">
          <el-empty v-if="comments.length === 0" description="暂无评论，来做第一个发言的人吧" />
          <div v-for="c in comments" :key="c.id" class="comment-item">
            <div class="c-header">
              <span class="c-user">{{ c.username }}</span>
              <span class="c-time">{{ new Date(c.created_at).toLocaleString() }}</span>
            </div>
            <div class="c-content">{{ c.content }}</div>
          </div>
        </div>
        <div class="comment-input-area" v-if="userLevel > 1">
          <el-input v-model="newComment" type="textarea" :rows="3" placeholder="写下你的想法..." />
          <el-button type="primary" style="margin-top: 10px; width: 100%;" @click="submitComment">发表评论</el-button>
        </div>
      </div>
    </el-drawer>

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
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, watch, computed, onMounted, onBeforeUnmount, nextTick } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ElMessage, ElMessageBox } from 'element-plus'; 
import request from '../utils/request';

import { 
  Lock, Download, Clock, Delete, Check, ArrowLeft, MoreFilled, 
  Document, Brush, Star, StarFilled, Share, ChatDotRound, 
  PriceTag, Expand 
} from '@element-plus/icons-vue';

const route = useRoute();
const router = useRouter();
const editorInstance = ref();

const userLevel = ref(Number(localStorage.getItem('level')) || 1);
const paramId = Array.isArray(route.params.id) ? route.params.id[0] : route.params.id;
const isNewDoc = ref(paramId === 'new');
const currentDocId = ref(paramId);
const initialFolderId = route.query.folder ? Number(route.query.folder) : null;

const loading = ref(false);
const saving = ref(false);
const saveStatus = ref('已加载');
const isReadyToSave = ref(false); 

const doc = ref({ 
  title: '', 
  content: '', 
  visibility_level: 5,
  tags: [] as string[]
});

let autoSaveTimer: ReturnType<typeof setTimeout> | null = null;
const titles = ref<any[]>([]);

// ===   TOC 大纲提取逻辑 ===
const handleEditorChange = (text: string) => {
  triggerAutoSave();
  extractTitles(text);
};

const extractTitles = (content: string) => {
  const reg = /(#+)\s+(.+)($|\n)/g;
  const found = [];
  let match;
  
  while ((match = reg.exec(content)) !== null) {
    //   这里的修改是关键：增加对捕获组的判断
    const levelStr = match[1]; // 即 # 号部分
    const titleStr = match[2]; // 即 标题文字部分

    if (levelStr && titleStr) { // 👈 只有当这两者都存在时，才执行逻辑
      found.push({
        level: levelStr.length,
        title: titleStr.trim(),
        lineIndex: content.substring(0, match.index).split('\n').length
      });
    }
  }
  titles.value = found;
};

const scrollToTitle = (lineIndex: number) => {
  editorInstance.value?.scrollToLine(lineIndex);
};

// ===   标签管理逻辑 ===
const tagInputVisible = ref(false);
const tagInputValue = ref('');
const TagInputRef = ref();

const showTagInput = () => {
  tagInputVisible.value = true;
  nextTick(() => { TagInputRef.value!.input!.focus(); });
};

const handleTagInputConfirm = () => {
  if (tagInputValue.value) {
    if (!doc.value.tags.includes(tagInputValue.value)) {
      doc.value.tags.push(tagInputValue.value);
    }
  }
  tagInputVisible.value = false;
  tagInputValue.value = '';
};

const handleCloseTag = (tag: string) => {
  doc.value.tags.splice(doc.value.tags.indexOf(tag), 1);
};

// === 原有核心功能 (保持不变) ===
const currentTheme = ref('#FFFFFF');
const changeTheme = (color: string) => { currentTheme.value = color; };
const isFavorited = ref(false);
const commentDrawer = ref(false);
const comments = ref<any[]>([]);
const newComment = ref('');
const loadingComments = ref(false);

const statusClass = computed(() => {
  if (saveStatus.value === '已保存') return 'is-saved';
  if (saveStatus.value === '保存中...') return 'is-saving';
  return 'is-unsaved';
});

const loadDocument = async () => {
  if (isNewDoc.value) {
    if (userLevel.value === 1) { ElMessage.error('L1访客无权新建文档！'); router.push('/home'); return; }
    saveStatus.value = '未保存';
    setTimeout(() => { isReadyToSave.value = true; }, 500);
    return;
  }
  loading.value = true;
  try {
    const res = await request.get(`/documents/${currentDocId.value}/`);
    // 兼容后端 tags 格式
    const data = res.data;
    if (data.tags && typeof data.tags === 'string') {
      data.tags = data.tags.split(',').filter(Boolean);
    } else if (!data.tags) {
      data.tags = [];
    }
    doc.value = { ...data, visibility_level: data.visibility_level ?? 1 };
    saveStatus.value = '已保存';
    extractTitles(doc.value.content);
    
    if (userLevel.value > 1) {
      request.post(`/documents/${currentDocId.value}/view/`);
      const favRes = await request.get(`/documents/${currentDocId.value}/favorite-status/`);
      isFavorited.value = favRes.data.is_favorited;
    }
    setTimeout(() => { isReadyToSave.value = true; }, 500);
  } catch (err: any) {
    ElMessage.error('无法加载文档');
    router.push('/home');
  } finally { loading.value = false; }
};

// ===  替换为终极防御版保存逻辑（修复 TS 报错版） ===
const saveDocument = async () => {
  if (!isReadyToSave.value || userLevel.value === 1) return; 
  saving.value = true; 
  saveStatus.value = '保存中...';

  try {
    // 🛡️ 让 TypeScript 闭嘴：将 doc.value 视为 any 类型，跳过严格属性检查
    const currentDoc: any = doc.value;

    const payload: any = {
      title: currentDoc.title || '无标题文档',
      content: currentDoc.content || '',
      visibility_level: currentDoc.visibility_level || 5,
      tags: Array.isArray(currentDoc.tags) ? currentDoc.tags : [],
    };

    // 针对 folder 的空值处理：确保传给 Django 的是纯正的 null
    if (isNewDoc.value) {
      payload.folder = initialFolderId || null;
    } else if (currentDoc.folder !== undefined) {
      payload.folder = currentDoc.folder || null;
    }

    if (isNewDoc.value) {
      const res = await request.post('/documents/', payload);
      currentDocId.value = res.data.id.toString();
      isNewDoc.value = false; 
      router.replace({ params: { id: currentDocId.value }, query: route.query });
    } else {
      await request.patch(`/documents/${currentDocId.value}/`, payload);
    }
    
    saveStatus.value = '已保存';

  } catch (err: any) { 
    saveStatus.value = '保存失败'; 
    if (err.response && err.response.data) {
      const errorDetail = JSON.stringify(err.response.data);
      ElMessage.error(`后端拒绝保存: ${errorDetail.substring(0, 100)}`);
      console.error('后端详细报错信息:', err.response.data);
    } else {
      ElMessage.warning('保存请求被中断或网络异常，请稍后重试');
      console.error('网络请求异常:', err);
    }
  } finally { 
    saving.value = false; 
  }
};

const triggerAutoSave = () => {
  if (!isReadyToSave.value || userLevel.value === 1) return; 
  saveStatus.value = '未保存';
  if (autoSaveTimer) clearTimeout(autoSaveTimer);
  autoSaveTimer = setTimeout(() => { saveDocument(); }, 2000);
};

// 收藏/分享/评论/导出 (保持代码一致性)
const toggleFavorite = async () => {
  try {
    const res = await request.post(`/documents/${currentDocId.value}/favorite/`);
    isFavorited.value = res.data.is_favorited;
    ElMessage.success(res.data.message);
  } catch (err) { ElMessage.error('操作失败'); }
};
const generateShare = async () => {
  try {
    const res = await request.post(`/documents/${currentDocId.value}/share/`);
    const link = `${window.location.origin}/share/${res.data.share_uuid}`;
    navigator.clipboard.writeText(link);
    ElMessage.success('分享链接已复制！');
  } catch (err) { ElMessage.error('生成分享失败'); }
};
const fetchComments = async () => {
  loadingComments.value = true;
  try {
    const res = await request.get(`/documents/${currentDocId.value}/comments/`);
    comments.value = res.data;
  } catch (err) { ElMessage.error('获取评论失败'); } finally { loadingComments.value = false; }
};
const submitComment = async () => {
  if (!newComment.value.trim()) return ElMessage.warning('请输入内容');
  try {
    await request.post(`/documents/${currentDocId.value}/comments/`, { content: newComment.value });
    newComment.value = ''; fetchComments(); ElMessage.success('评论成功');
  } catch (err) { ElMessage.error('发表评论失败'); }
};
watch(commentDrawer, (val) => { if (val) fetchComments(); });

const handleMoreCommand = (command: string) => {
  if (command === 'history') openHistoryDrawer();
  else if (command === 'delete') deleteDocument();
  else if (command.startsWith('export_')) handleExport(command.replace('export_', ''));
};

// 辅助函数：将二进制文件流触发浏览器下载
const downloadBlob = (blob: Blob, filename: string) => {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  window.URL.revokeObjectURL(url);
};

// 核心功能：处理各种格式的文档导出
const handleExport = async (command: string) => {
  const title = doc.value.title || '无标题文档';
  
  if (command === 'md') {
    const blob = new Blob([doc.value.content], { type: 'text/markdown;charset=utf-8' });
    downloadBlob(blob, `${title}.md`);
    ElMessage.success('Markdown 源文件导出成功');
    return;
  }

  ElMessage.info(`正在由服务器生成 ${command.toUpperCase()} 文件，请稍候...`);
  try {
    //  核武器：不再请求 /export/，而是直接请求原本用来获取文档的通用接口，附加参数骗过路由器！
    const res = await request.get(`/documents/${currentDocId.value}/?export_format=${command}`, {
      responseType: 'blob' 
    });
    
    let ext = command;
    if (command === 'word') ext = 'docx';
    
    downloadBlob(res.data, `${title}.${ext}`);
    ElMessage.success(`🎉 ${command.toUpperCase()} 导出成功！`);
  } catch (error) {
    console.error('导出请求失败:', error);
    ElMessage.error('导出失败，请检查后端服务是否正常');
  }
};
// ==============================================================

const historyDrawer = ref(false); const loadingHistory = ref(false); const versions = ref<any[]>([]);
const openHistoryDrawer = async () => { historyDrawer.value = true; loadingHistory.value = true; try { const res = await request.get(`/documents/${currentDocId.value}/versions/`); versions.value = res.data; } catch (error) { ElMessage.error('获取历史失败'); } finally { loadingHistory.value = false; } };
const revertToVersion = (versionId: number) => { ElMessageBox.confirm('确定恢复到此版本？', '恢复', { type: 'warning' }).then(async () => { const res = await request.get(`/versions/${versionId}/`); doc.value.title = res.data.title; doc.value.content = res.data.content; historyDrawer.value = false; saveStatus.value = '未保存'; ElMessage.success('已恢复'); }).catch(() => {}); };
const deleteDocument = () => { ElMessageBox.confirm('确定永久删除？', '警告', { type: 'error' }).then(async () => { await request.delete(`/documents/${currentDocId.value}/`); ElMessage.success('已删除'); router.push('/home'); }).catch(() => {}); };

const goBack = () => { if (saveStatus.value === '未保存' && userLevel.value > 1) saveDocument().then(() => router.push('/home')); else router.push('/home'); };
onBeforeUnmount(() => { if (autoSaveTimer) clearTimeout(autoSaveTimer); });
onMounted(loadDocument);
</script>

<style scoped>
.editor-layout { height: 100vh; display: flex; flex-direction: column; background-color: #F5F7FA; }
.editor-header { 
  background-color: rgba(255, 255, 255, 0.95); backdrop-filter: blur(12px); 
  border-bottom: 1px solid #E8E8E8; display: flex; justify-content: space-between; align-items: center; 
  padding: 0 24px; height: 60px; z-index: 100; 
}
.header-left, .header-right { display: flex; align-items: center; gap: 12px; }
.header-left { flex: 1; }
.back-btn { border: none; background: #f0f2f5; color: #606266; }
.title-input { width: 450px; }
:deep(.title-input .el-input__wrapper) { box-shadow: none !important; background: transparent; padding: 0; font-size: 20px; font-weight: 600; color: #262626; }

.status-indicator { display: flex; align-items: center; gap: 6px; font-size: 13px; color: #909399; }
.status-dot { width: 6px; height: 6px; border-radius: 50%; }
.status-dot.is-saved { background-color: #67c23a; }
.status-dot.is-saving { background-color: #e6a23c; animation: pulse 1s infinite; }
.status-dot.is-unsaved { background-color: #f56c6c; }

.action-group { display: flex; gap: 6px; border-right: 1px solid #E8E8E8; padding-right: 12px; margin-right: 6px; }
.glass-btn { border: none; background: transparent; font-size: 18px; color: #595959; }
.glass-btn:hover { background-color: #F0F0F0; border-radius: 6px; }
.icon-only-btn { width: 36px; height: 36px; padding: 0; }
.is-active-star { color: #FAAD14 !important; }

.editor-main { flex: 1; padding: 24px 0; overflow-y: auto; }
.editor-content-wrapper { display: flex; justify-content: center; position: relative; width: 100%; min-height: 100%; }

.paper-container {
  width: 900px; min-height: 100%; border-radius: 4px; border: 1px solid #E8E8E8;
  box-shadow: 0 4px 16px rgba(0,0,0,0.06); transition: background-color 0.3s ease;
  display: flex; flex-direction: column;
}

/*   标签栏样式 */
.tag-section {
  padding: 16px 32px 0 32px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
}
.tag-icon { color: #909399; font-size: 14px; }
.doc-tag { border: none; background: rgba(64, 158, 255, 0.1); color: #409EFF; }
.tag-input { width: 80px; }

/*   TOC 侧边栏样式 */
.toc-sidebar {
  position: sticky; top: 0; width: 220px; height: fit-content; max-height: calc(100vh - 120px);
  margin-left: 20px; background: transparent; padding: 10px;
}
.toc-header {
  display: flex; align-items: center; gap: 8px; padding: 8px;
  font-weight: bold; color: #595959; font-size: 14px; border-bottom: 1px solid #e8e8e8;
}
.toc-list { padding-top: 10px; }
.toc-item {
  padding: 6px 12px; cursor: pointer; border-radius: 4px; font-size: 13px; color: #595959;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; transition: 0.2s;
}
.toc-item:hover { background: #E8E8E8; color: #409EFF; }
.toc-level-1 { font-weight: bold; padding-left: 12px; }
.toc-level-2 { padding-left: 24px; color: #8c8c8c; }
.toc-level-3 { padding-left: 36px; font-size: 12px; color: #bfbfbf; }

:deep(.v-md-editor) { box-shadow: none !important; background: transparent !important; }
:deep(.v-md-editor__toolbar) { background: transparent !important; border-bottom: 1px dashed #E8E8E8; padding: 10px 20px; }
:deep(.v-md-editor__main) { background: transparent !important; }

/* 评论/历史列表样式保留原有 */
.comment-container { display: flex; flex-direction: column; height: 100%; }
.comment-list { flex: 1; overflow-y: auto; padding-right: 10px; }
.comment-item { margin-bottom: 16px; padding: 12px; background: #F9FAFC; border-radius: 8px; }
.c-header { display: flex; justify-content: space-between; margin-bottom: 8px; }
.c-user { font-weight: bold; color: #409EFF; font-size: 13px; }
.c-time { font-size: 12px; color: #A8ABB2; }
.c-content { font-size: 14px; color: #303133; line-height: 1.5; }
.comment-input-area { margin-top: 16px; border-top: 1px solid #EBEEF5; padding-top: 16px; }

@keyframes pulse { 0% { opacity: 1; } 50% { opacity: 0.4; } 100% { opacity: 1; } }
</style>