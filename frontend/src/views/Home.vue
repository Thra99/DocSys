<template>
  <div class="home-container">
    <el-header class="app-header">
      <div class="logo">
        <span class="logo-text">{{ systemName }}</span>
        <el-button v-if="userLevel === 5" type="primary" link :icon="Edit" @click="sysNameDialogVisible = true" />
      </div>

      <div class="global-search-trigger" @click="globalSearchVisible = true">
        <el-icon><Search /></el-icon>
        <span>搜索全库文档...</span>
        <div class="shortcut-key">Ctrl K</div>
      </div>
      
      <div class="user-info">
        <el-tag type="success" effect="dark" class="level-tag">L{{ userLevel }}</el-tag>
        
        <el-dropdown trigger="click" @command="handleUserCommand">
          <div class="user-dropdown-link">
            <el-avatar :size="28" class="user-avatar">{{ username.charAt(0).toUpperCase() }}</el-avatar>
            <span class="username">{{ username }}</span>
            <el-icon><ArrowDown /></el-icon>
          </div>
          <template #dropdown>
            <el-dropdown-menu class="modern-dropdown">
              <el-dropdown-item command="profile" :icon="User">个人资料</el-dropdown-item>
              <el-dropdown-item v-if="userLevel > 2" command="management" :icon="Setting">用户权限管理</el-dropdown-item>
              
              <el-dropdown-item command="favorites" :icon="Star" divided>⭐️ 我的收藏</el-dropdown-item>
              <el-dropdown-item command="history" :icon="Clock">🕒 最近浏览 (近一周)</el-dropdown-item>
              
              <el-dropdown-item command="logout" :icon="SwitchButton" divided class="danger-item">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </el-header>

    <el-container class="main-container">
      <el-aside width="280px" class="sidebar">
        <div class="sidebar-header">
          <span class="title">目录结构</span>
          <el-button v-if="userLevel > 1" type="primary" size="small" :icon="Plus" circle @click="openFolderDialog(null, 0)" title="新建根目录" />
        </div>
        <el-scrollbar style="flex: 1;">
          <el-menu :default-active="activeMenuIndex" class="folder-menu" :unique-opened="false">
            <el-menu-item index="root" @click="selectFolder(null)">
              <el-icon><Folder /></el-icon><span>全部文档 (根目录)</span>
            </el-menu-item>
            <component v-for="node in mixedTree" :key="node.uniqueKey" :is="renderMixedNode(node, 1)" />
          </el-menu>
        </el-scrollbar>
        
        <div class="hot-docs-section" v-if="hotDocs.length > 0">
          <div class="hot-header">
            <el-icon class="hot-icon"><TrendCharts /></el-icon>
            <span>热门文档 TOP 5</span>
          </div>
          <div class="hot-list">
            <div v-for="(doc, index) in hotDocs" :key="doc.id" class="hot-item" @click="openViewDrawer(doc.id)">
              <span :class="['hot-rank', `rank-${index + 1}`]">{{ index + 1 }}</span>
              <span class="hot-title">{{ doc.title }}</span>
              <span class="hot-count"><el-icon><View /></el-icon> {{ doc.view_count || 0 }}</span>
            </div>
          </div>
        </div>
      </el-aside>

      <el-main class="content-area" v-loading="loading">
        <div class="content-header">
          <div class="breadcrumb">
            <el-breadcrumb separator="/" class="custom-breadcrumb">
              <el-breadcrumb-item>
                <a @click.prevent="selectFolder(null)"><el-icon style="vertical-align: text-bottom; margin-right: 4px;"><HomeFilled /></el-icon>首页</a>
              </el-breadcrumb-item>
              <el-breadcrumb-item v-for="crumb in breadcrumbPath" :key="crumb.id">
                <a @click.prevent="selectFolder(crumb.id)">{{ crumb.name }}</a>
              </el-breadcrumb-item>
            </el-breadcrumb>
          </div>
          <div class="toolbar">
            <el-input v-model="searchQuery" placeholder="当前目录内搜索..." :prefix-icon="Search" clearable @clear="handleSearch" @keyup.enter="handleSearch" class="search-input" />
            <el-button type="primary" :icon="Search" @click="handleSearch">搜索</el-button>
            <el-button v-if="userLevel > 1" type="success" :icon="Plus" @click="createNewDoc">新建文档</el-button>
          </div>
        </div>

        <el-table :data="displayDocs" class="doc-table" border stripe>
          <el-table-column label="文档标题" min-width="250">
            <template #default="scope">
              <div class="doc-title-wrapper">
                <el-icon class="doc-icon"><Document /></el-icon>
                <el-link type="primary" :underline="false" @click="openViewDrawer(scope.row.id)" class="doc-link">{{ scope.row.title }}</el-link>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="visibility_level" label="机密等级" width="100" align="center">
            <template #default="scope"><el-tag :type="scope.row.visibility_level >= 4 ? 'danger' : 'info'" size="small">L{{ scope.row.visibility_level }}</el-tag></template>
          </el-table-column>
          
          <el-table-column prop="view_count" label="阅读量" width="100" align="center">
            <template #default="scope">
              <span class="view-count-tag"><el-icon><View /></el-icon> {{ scope.row.view_count || 0 }}</span>
            </template>
          </el-table-column>

          <el-table-column prop="updated_at" label="最后更新" width="180">
            <template #default="scope"><span class="time-text">{{ new Date(scope.row.updated_at).toLocaleString() }}</span></template>
          </el-table-column>

          <el-table-column v-if="userLevel > 1" label="操作" width="220" fixed="right">
            <template #default="scope">
              <el-button type="primary" link :icon="Edit" @click="goToEditor(scope.row.id)">编辑</el-button>
              <el-button type="warning" link :icon="Rank" @click="openMoveDialog(scope.row)">移动</el-button>
              <el-button type="danger" link :icon="Delete" @click="deleteDoc(scope.row.id)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-main>
    </el-container>

    <el-dialog v-model="globalSearchVisible" title="全局模糊搜索" width="650px" class="cmd-k-dialog" :show-close="false" top="10vh">
      <el-input 
        v-model="globalSearchQuery" 
        @input="handleGlobalSearchInput"
        placeholder="输入你想找的文档标题或正文内容..." 
        ref="searchInputRef" 
        size="large" 
        :prefix-icon="Search" 
        clearable 
      />
      <div class="search-results" v-loading="searching">
        <el-empty v-if="globalSearchQuery && globalSearchResults.length === 0 && !searching" description="知识库中没有找到相关文档" :image-size="80" />
        <div v-else-if="!globalSearchQuery" class="search-hint">💡 试试搜索项目名称、API文档或操作指南</div>
        <div v-else class="result-list">
          <div v-for="item in globalSearchResults" :key="item.id" class="result-item" @click="handleGlobalSearchResult(item.id)">
            <el-icon class="result-icon"><Document /></el-icon>
            <div class="result-info">
              <div class="result-title">{{ item.title }}</div>
              <div class="result-snippet" v-if="item.snippet">{{ item.snippet }}</div>
              <div class="result-path">所在路径: {{ getDocPathString(item.folder) }}</div>
            </div>
          </div>
        </div>
      </div>
    </el-dialog>

    <el-dialog v-model="dialogVisible" :title="folderForm.parent ? '新建子文件夹' : '新建文件夹'" width="420px">
      <el-form :model="folderForm" label-width="80px">
        <el-form-item label="名称"><el-input v-model="folderForm.name" placeholder="请输入文件夹名称" maxlength="20" show-word-limit /></el-form-item>
        <el-form-item label="可见等级">
          <el-select v-model="folderForm.visibility_level" style="width: 100%;">
            <el-option label="L1 公开" :value="1" /><el-option label="L2 内部" :value="2" /><el-option label="L3 跨部门" :value="3" /><el-option label="L4 核心机密" :value="4" /><el-option label="L5 私有" :value="5" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer><el-button @click="dialogVisible = false">取消</el-button><el-button type="primary" @click="submitFolder">确认创建</el-button></template>
    </el-dialog>

    <el-dialog v-model="sysNameDialogVisible" title="定制系统名称" width="400px">
      <el-input v-model="newSysName" placeholder="例如：我的知识库" />
      <template #footer><el-button @click="sysNameDialogVisible = false">取消</el-button><el-button type="primary" @click="submitSysName">保存修改</el-button></template>
    </el-dialog>

    <el-dialog v-model="moveDialogVisible" title="移动文档位置" width="450px">
      <el-form label-position="top">
        <el-form-item label="选择目标文件夹">
          <el-tree-select v-model="moveForm.targetFolder" :data="[{ id: 'root', name: '根目录 (无文件夹)' }, ...folderTree]" :props="{ label: 'name', value: 'id', children: 'children' }" placeholder="请选择" check-strictly style="width: 100%;" />
        </el-form-item>
      </el-form>
      <template #footer><el-button @click="moveDialogVisible = false">取消</el-button><el-button type="primary" @click="submitMove" :loading="moving">确认移动</el-button></template>
    </el-dialog>

    <el-drawer v-model="viewDrawerVisible" :title="viewDoc.title" size="50%" destroy-on-close>
      <div v-loading="viewLoading" class="preview-container"><v-md-editor v-model="viewDoc.content" mode="preview"></v-md-editor></div>
      <template #footer>
        <el-button @click="viewDrawerVisible = false">关闭</el-button>
        <el-button v-if="userLevel > 1" type="primary" :icon="Edit" @click="goToEditor(viewDoc.id)">进入编辑</el-button>
      </template>
    </el-drawer>

    <el-drawer v-model="favDrawerVisible" title="⭐️ 我的收藏" size="350px">
      <div v-loading="loadingFav" class="action-drawer-content">
        <div v-if="favDocs.length > 0" class="card-list">
          <div v-for="item in favDocs" :key="item.id" class="doc-card" @click="openViewDrawer(item.document_info.id)">
            <el-icon class="card-icon star-icon"><StarFilled /></el-icon>
            <div class="card-info">
              <div class="card-title">{{ item.document_info.title }}</div>
              <div class="card-time">收藏于: {{ new Date(item.created_at).toLocaleDateString() }}</div>
            </div>
          </div>
        </div>
        <el-empty v-else description="暂无收藏文档，去文档编辑页点个星吧！" />
      </div>
    </el-drawer>

    <el-drawer v-model="historyDrawerVisible" title="🕒 最近浏览 (近一周)" size="350px">
      <div v-loading="loadingHistory" class="action-drawer-content" style="padding-left: 10px;">
        <el-timeline v-if="historyDocs.length > 0">
          <el-timeline-item v-for="item in historyDocs" :key="item.id" :timestamp="new Date(item.viewed_at).toLocaleString()" placement="top" type="primary">
            <div class="doc-card history-card" @click="openViewDrawer(item.document_info.id)">
              <el-icon class="card-icon"><Document /></el-icon>
              <div class="card-info">
                <div class="card-title">{{ item.document_info.title }}</div>
              </div>
            </div>
          </el-timeline-item>
        </el-timeline>
        <el-empty v-else description="最近一周暂无浏览记录" />
      </div>
    </el-drawer>

  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, h, nextTick, onUnmounted } from 'vue';
import { useRouter } from 'vue-router';
import { ElMessage, ElMessageBox, ElIcon, ElSubMenu, ElMenuItem } from 'element-plus';
import request from '../utils/request';
import { 
  Search, Plus, Edit, Delete, Folder, FolderOpened, Document, Rank, 
  HomeFilled, User, Setting, ArrowDown, Star, StarFilled, Clock, 
  SwitchButton, View, TrendCharts //  引入了小眼睛和排行榜的图标
} from '@element-plus/icons-vue';

const router = useRouter();
const loading = ref(false);
const username = ref(localStorage.getItem('nickname') || localStorage.getItem('username') || '用户');
const userLevel = ref(Number(localStorage.getItem('level')) || 1);
const systemName = ref('DocSys 知识库');
const sysNameDialogVisible = ref(false);
const newSysName = ref('');

const rawFolders = ref<any[]>([]);
const folderTree = ref<any[]>([]);
const allDocs = ref<any[]>([]);

const currentFolderId = ref<number | null>(null);
const currentFolderName = ref('全部文档 (根目录)');
const activeMenuIndex = ref('root');

const dialogVisible = ref(false);
const folderForm = ref({ name: '', parent: null as number | null, visibility_level: 1 });
const searchQuery = ref('');
const moveDialogVisible = ref(false);
const moving = ref(false);
const moveForm = ref({ docId: null as number | null, targetFolder: '' as string });
const viewDrawerVisible = ref(false);
const viewLoading = ref(false);
const viewDoc = ref({ id: 0, title: '', content: '' });

const favDrawerVisible = ref(false);
const loadingFav = ref(false);
const favDocs = ref<any[]>([]);

const historyDrawerVisible = ref(false);
const loadingHistory = ref(false);
const historyDocs = ref<any[]>([]);

const globalSearchVisible = ref(false);
const globalSearchQuery = ref('');
const searchInputRef = ref();
const globalSearchResults = ref<any[]>([]);
const searching = ref(false);
let searchTimeout: ReturnType<typeof setTimeout> | null = null;

//  新增：计算最热门的 5 篇文档
const hotDocs = computed(() => {
  return [...allDocs.value]
    .sort((a, b) => (b.view_count || 0) - (a.view_count || 0))
    .slice(0, 5);
});

const handleGlobalSearchInput = () => {
  if (!globalSearchQuery.value) { globalSearchResults.value = []; return; }
  if (searchTimeout) clearTimeout(searchTimeout);
  searching.value = true;
  searchTimeout = setTimeout(async () => {
    try {
      const res = await request.get(`/search/?q=${encodeURIComponent(globalSearchQuery.value)}`);
      globalSearchResults.value = res.data;
    } catch (err) { console.error('检索失败', err); } finally { searching.value = false; }
  }, 300);
};

const handleGlobalSearchResult = (docId: number) => {
  globalSearchVisible.value = false; globalSearchQuery.value = ''; globalSearchResults.value = [];
  openViewDrawer(docId);
};

const handleKeyDown = (e: KeyboardEvent) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault(); globalSearchVisible.value = true; nextTick(() => { searchInputRef.value?.focus(); });
  }
};

const getDocPathString = (folderId: number | null) => {
  if (!folderId) return '首页 (根目录)';
  let path = []; let currId = folderId;
  while (currId) {
    const folder = rawFolders.value.find(f => f.id === currId);
    if (folder) { path.unshift(folder.name); currId = folder.parent; } else break;
  }
  return path.join(' / ');
};

const breadcrumbPath = computed(() => {
  if (currentFolderId.value === null) return [];
  const path = []; let currId = currentFolderId.value;
  while (currId) {
    const folder = rawFolders.value.find(f => f.id === currId);
    if (folder) { path.unshift(folder); currId = folder.parent; } else break;
  }
  return path;
});

const mixedTree = computed(() => buildMixedTree(null));

const buildMixedTree = (parentId: number | null): any[] => {
  const folders = rawFolders.value.filter(f => f.parent === parentId).map(f => ({ ...f, isFolder: true, uniqueKey: `f-${f.id}`, children: buildMixedTree(f.id) }));
  const docs = allDocs.value.filter(d => d.folder === parentId).map(d => ({ ...d, isFolder: false, uniqueKey: `d-${d.id}` }));
  return [...folders, ...docs]; 
};

const buildFolderTree = (parentId: number | null): any[] => {
  return rawFolders.value.filter(item => item.parent === parentId).map(item => ({ ...item, children: buildFolderTree(item.id) }));
};

const renderMixedNode = (node: any, depth: number): any => {
  if (node.isFolder) {
    const hasChildren = node.children && node.children.length > 0;
    const actionButtons = userLevel.value > 1 ? h('div', { class: 'folder-actions' }, [
      h(ElIcon, { title: '新建', onClick: (e: Event) => { e.stopPropagation(); handleFolderCommand('add', node, depth); } }, { default: () => h(Plus) }),
      h(ElIcon, { title: '重命名', onClick: (e: Event) => { e.stopPropagation(); handleFolderCommand('rename', node); } }, { default: () => h(Edit) }),
      h(ElIcon, { title: '删除', class: 'del-icon', onClick: (e: Event) => { e.stopPropagation(); handleFolderCommand('delete', node); } }, { default: () => h(Delete) }),
    ]) : null;

    const renderTitle = () => h('div', { class: 'folder-item-row' }, [
      h('div', { class: 'folder-info', onClick: (e: Event) => { e.stopPropagation(); selectFolder(node.id); } }, [
        h(ElIcon, null, { default: () => h(hasChildren ? FolderOpened : Folder) }),
        h('span', { class: 'folder-name' }, node.name)
      ]), actionButtons
    ]);
    return h(ElSubMenu, { index: node.uniqueKey }, { title: renderTitle, default: () => node.children.map((child: any) => renderMixedNode(child, depth + 1)) });
  } else {
    const renderDocTitle = () => h('div', { class: 'folder-item-row doc-node' }, [
      h('div', { class: 'folder-info' }, [
        h(ElIcon, { class: 'doc-node-icon' }, { default: () => h(Document) }),
        h('span', { class: 'folder-name', title: node.title }, node.title)
      ])
    ]);
    return h(ElMenuItem, { index: node.uniqueKey, onClick: () => openViewDrawer(node.id) }, { default: renderDocTitle });
  }
};

const handleUserCommand = (command: string) => {
  if (command === 'profile') router.push('/profile');
  else if (command === 'management') router.push('/user-management');
  else if (command === 'logout') handleLogout();
  else if (command === 'favorites') openFavDrawer();
  else if (command === 'history') openHistoryDrawer();
};

const openFavDrawer = async () => { favDrawerVisible.value = true; loadingFav.value = true; try { const res = await request.get('/favorites/'); favDocs.value = res.data; } catch (err) { ElMessage.error('失败'); } finally { loadingFav.value = false; } };
const openHistoryDrawer = async () => { historyDrawerVisible.value = true; loadingHistory.value = true; try { const res = await request.get('/history/'); historyDocs.value = res.data; } catch (err) { ElMessage.error('失败'); } finally { loadingHistory.value = false; } };

const fetchData = async () => {
  loading.value = true;
  try {
    const [fRes, dRes] = await Promise.all([request.get('/folders/'), request.get('/documents/')]);
    rawFolders.value = fRes.data; allDocs.value = dRes.data; folderTree.value = buildFolderTree(null); 
  } catch (error) { ElMessage.error('加载失败'); } finally { loading.value = false; }
};

const selectFolder = (id: number | null) => {
  currentFolderId.value = id; activeMenuIndex.value = id ? `f-${id}` : 'root';
  if (id === null) currentFolderName.value = '全部文档';
  else { const folder = rawFolders.value.find(f => f.id === id); currentFolderName.value = folder ? folder.name : '文件夹'; }
  searchQuery.value = '';
};

const handleFolderCommand = (command: string, folder: any, depth?: number) => {
  if (command === 'add') {
    if (depth && depth >= 5) return ElMessage.warning('不能超过 5 层');
    folderForm.value = { name: '', parent: folder.id, visibility_level: folder.visibility_level }; dialogVisible.value = true;
  } else if (command === 'rename') {
    ElMessageBox.prompt('请输入新的文件夹名称', '重命名', { inputValue: folder.name }).then(async (data: any) => {
      if (!data.value) return; await request.patch(`/folders/${folder.id}/`, { name: data.value }); ElMessage.success('成功'); fetchData();
    });
  } else if (command === 'delete') { deleteFolder(folder.id, folder.name); }
};

const openFolderDialog = (parentId: number | null, depth: number) => {
  if (depth >= 5) return ElMessage.warning('超过 5 层');
  folderForm.value = { name: '', parent: parentId, visibility_level: userLevel.value }; dialogVisible.value = true;
};
const submitFolder = async () => { if (!folderForm.value.name) return ElMessage.warning('名称不能为空'); await request.post('/folders/', folderForm.value); ElMessage.success('成功'); dialogVisible.value = false; fetchData(); };
const deleteFolder = (id: number, name: string) => { ElMessageBox.confirm(`确定删除 "${name}" 吗？这会同时删除其下的所有内容！`, '危险警告', { type: 'error' }).then(async () => { await request.delete(`/folders/${id}/`); if (currentFolderId.value === id) selectFolder(null); fetchData(); ElMessage.success('已彻底删除'); }); };
const displayDocs = computed(() => {
  if (searchQuery.value) { const q = searchQuery.value.toLowerCase(); return allDocs.value.filter(d => d.title.toLowerCase().includes(q)); }
  return allDocs.value.filter(doc => doc.folder === currentFolderId.value);
});

const handleSearch = () => { if (searchQuery.value) { currentFolderId.value = null; activeMenuIndex.value = 'root'; } currentFolderName.value = searchQuery.value ? `搜索: ${searchQuery.value}` : '全部文档'; };
const createNewDoc = () => { router.push(currentFolderId.value ? `/editor/new?folder=${currentFolderId.value}` : '/editor/new'); };

//  更新：打开预览时触发统计，并让前端数字瞬间 +1
const openViewDrawer = async (id: number) => {
  viewDrawerVisible.value = true; viewLoading.value = true;
  try { 
    const res = await request.get(`/documents/${id}/`); 
    viewDoc.value = res.data; 
    
    // 触发后端计数接口
    request.post(`/documents/${id}/view/`);
    
    // 前端无感 +1，让用户立刻看到效果
    const targetDoc = allDocs.value.find(d => d.id === id);
    if (targetDoc) targetDoc.view_count = (targetDoc.view_count || 0) + 1;
    
  } finally { viewLoading.value = false; }
};

const openMoveDialog = (doc: any) => { moveForm.value = { docId: doc.id, targetFolder: doc.folder || 'root' }; moveDialogVisible.value = true; };
const submitMove = async () => { moving.value = true; const target = moveForm.value.targetFolder === 'root' ? null : moveForm.value.targetFolder; await request.patch(`/documents/${moveForm.value.docId}/`, { folder: target }); ElMessage.success('移动成功'); moveDialogVisible.value = false; fetchData(); moving.value = false; };
const goToEditor = (id: number) => router.push(`/editor/${id}`);
const deleteDoc = (id: number) => { ElMessageBox.confirm('确定删除吗？', '提示').then(async () => { await request.delete(`/documents/${id}/`); fetchData(); ElMessage.success('已删除'); }); };
const fetchSystemName = async () => { const res = await request.get('/system-setting/'); systemName.value = res.data.system_name || 'DocSys 知识库'; newSysName.value = systemName.value; };
const submitSysName = async () => { await request.put('/system-setting/', { system_name: newSysName.value }); systemName.value = newSysName.value; sysNameDialogVisible.value = false; ElMessage.success('已更新'); };
const handleLogout = () => { localStorage.clear(); router.push('/login'); };

onMounted(() => { fetchSystemName(); fetchData(); window.addEventListener('keydown', handleKeyDown); });
onUnmounted(() => { window.removeEventListener('keydown', handleKeyDown); });
</script>

<style scoped>
.home-container { height: 100vh; display: flex; flex-direction: column; background: #f5f7fa; }
.app-header { background: #1a1c1e; color: #fff; display: flex; justify-content: space-between; align-items: center; padding: 0 24px; box-shadow: 0 2px 10px rgba(0,0,0,0.2); z-index: 10; }
.logo-text { font-size: 18px; font-weight: bold; background: linear-gradient(45deg, #409eff, #67c23a); background-clip: text; -webkit-background-clip: text; -webkit-text-fill-color: transparent; }

.global-search-trigger { display: flex; align-items: center; gap: 8px; background: rgba(255, 255, 255, 0.1); border-radius: 6px; padding: 6px 12px; width: 280px; cursor: pointer; color: #a3a6ad; transition: 0.3s; }
.global-search-trigger:hover { background: rgba(255, 255, 255, 0.2); color: #fff; }
.shortcut-key { margin-left: auto; background: rgba(255,255,255,0.15); padding: 2px 6px; border-radius: 4px; font-size: 12px; font-family: monospace; }

.user-info { display: flex; align-items: center; gap: 12px; }
.user-dropdown-link { display: flex; align-items: center; gap: 8px; cursor: pointer; color: #ffffff; padding: 4px 12px 4px 6px; border-radius: 20px; background: rgba(255, 255, 255, 0.1); transition: all 0.3s ease; }
.user-dropdown-link:hover { background: rgba(255, 255, 255, 0.2); }
.user-avatar { background: #409eff; font-weight: bold; font-size: 14px; }
.username { font-size: 14px; font-weight: 500; }
.modern-dropdown { min-width: 160px; border-radius: 8px; }
.danger-item { color: #f56c6c !important; }

.main-container { flex: 1; overflow: hidden; }
.sidebar { background: #fff; border-right: 1px solid #e4e7ed; display: flex; flex-direction: column; }
.sidebar-header { padding: 16px; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #f0f0f0; }
.sidebar-header .title { font-weight: bold; color: #303133; font-size: 15px; }
.folder-menu { border-right: none; }

:deep(.folder-item-row) { display: flex; justify-content: space-between; align-items: center; width: 100%; padding-right: 10px; }
:deep(.folder-info) { display: flex; align-items: center; gap: 8px; flex: 1; overflow: hidden; }
:deep(.folder-name) { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
:deep(.doc-node) { color: #606266; font-size: 13px; }
:deep(.doc-node-icon) { color: #a8abb2; }
:deep(.folder-actions) { display: none; gap: 8px; color: #909399; }
:deep(.el-menu-item:hover) .folder-actions, :deep(.el-sub-menu__title:hover) .folder-actions { display: flex; }
:deep(.folder-actions .el-icon:hover) { color: #409eff; cursor: pointer; }
:deep(.folder-actions .del-icon:hover) { color: #f56c6c; }

/*  新增：热门文档侧边栏样式 */
.hot-docs-section { margin-top: auto; padding: 16px; border-top: 1px solid #f0f0f0; background: #fafbfc; }
.hot-header { display: flex; align-items: center; gap: 6px; font-weight: bold; color: #f56c6c; margin-bottom: 12px; font-size: 13px; }
.hot-list { display: flex; flex-direction: column; gap: 10px; }
.hot-item { display: flex; align-items: center; gap: 8px; cursor: pointer; transition: 0.2s; font-size: 13px; padding: 4px; border-radius: 4px; }
.hot-item:hover { transform: translateX(4px); background: #fff; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
.hot-rank { width: 16px; height: 16px; line-height: 16px; text-align: center; border-radius: 4px; background: #e4e7ed; color: #fff; font-size: 11px; font-weight: bold; }
.rank-1 { background: #f56c6c; }
.rank-2 { background: #e6a23c; }
.rank-3 { background: #e6a23c; opacity: 0.8; }
.hot-title { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: #606266; font-weight: 500;}
.hot-count { display: flex; align-items: center; gap: 4px; color: #a8abb2; font-size: 12px; }

.content-area { padding: 24px; }
.content-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.custom-breadcrumb { font-size: 16px; font-weight: 500; }
.custom-breadcrumb a { cursor: pointer !important; color: #606266; transition: color 0.2s; font-weight: bold; }
.custom-breadcrumb a:hover { color: #409eff; }
.toolbar { display: flex; gap: 12px; }
.search-input { width: 300px; }
.doc-table { border-radius: 8px; overflow: hidden; box-shadow: 0 4px 12px rgba(0,0,0,0.05); }
.doc-title-wrapper { display: flex; align-items: center; gap: 10px; }
.doc-icon { color: #409eff; font-size: 18px; }
.doc-link { font-weight: 500; font-size: 15px; }

/*  新增：表格小眼睛图标样式 */
.view-count-tag { display: flex; align-items: center; justify-content: center; gap: 4px; color: #909399; font-weight: 500;}

.time-text { color: #909399; font-size: 13px; }
.preview-container { height: 100%; padding: 0 20px; }

.search-results { margin-top: 16px; max-height: 400px; overflow-y: auto; }
.search-hint { text-align: center; color: #909399; padding: 40px 0; font-size: 14px; }
.result-list { display: flex; flex-direction: column; gap: 8px; }
.result-item { display: flex; align-items: flex-start; gap: 12px; padding: 12px; border-radius: 8px; cursor: pointer; background: #f8f9fa; transition: 0.2s; }
.result-item:hover { background: #eef2f8; transform: translateX(4px); border-left: 4px solid #409eff; }
.result-icon { font-size: 20px; color: #409eff; margin-top: 2px; }
.result-info { flex: 1; overflow: hidden; }
.result-title { font-weight: 500; color: #303133; font-size: 15px; }
.result-snippet { font-size: 13px; color: #606266; margin-top: 6px; line-height: 1.5; overflow: hidden; text-overflow: ellipsis; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; }
.result-path { font-size: 12px; color: #a8abb2; margin-top: 6px; }

.action-drawer-content { padding: 10px; }
.card-list { display: flex; flex-direction: column; gap: 12px; }
.doc-card { display: flex; align-items: center; gap: 12px; padding: 12px; background: #f8f9fa; border-radius: 8px; cursor: pointer; transition: all 0.2s ease; border: 1px solid transparent; }
.doc-card:hover { background: #eef2f8; transform: translateY(-2px); border-color: #d9e6f9; }
.history-card { margin-bottom: 8px; }
.card-icon { font-size: 20px; color: #409eff; }
.star-icon { color: #faad14; }
.card-info { display: flex; flex-direction: column; gap: 4px; }
.card-title { font-weight: 500; color: #303133; font-size: 14px; }
.card-time { font-size: 12px; color: #909399; }
</style>