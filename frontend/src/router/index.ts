import { createRouter, createWebHistory } from 'vue-router';
import type { RouteRecordRaw } from 'vue-router'; 

const routes: Array<RouteRecordRaw> = [
  { path: '/', redirect: '/login' },
  { path: '/login', component: () => import('../views/Login.vue') },
  { path: '/register', component: () => import('../views/Register.vue') },
  { path: '/home', component: () => import('../views/Home.vue') },
  { path: '/editor/:id', component: () => import('../views/DocEditor.vue') },
  { 
    path: '/users', 
    name: 'UserManagement', 
    component: () => import('../views/UserManagement.vue'), 
    meta: { requiresAuth: true, minLevel: 5 } 
  },
  // 在你的路由数组里加一项，比如放在 /home 的子路由，或者平级路由都可以。
// 这里我把它配成顶层路由的示例：
{
  path: '/profile',
  name: 'Profile',
  component: () => import('../views/Profile.vue')
},
// 在 routes 数组中添加
{
  path: '/user-management',
  name: 'UserManagement',
  component: () => import('../views/UserManagement.vue') // 确保路径正确
},
];

const router = createRouter({
  history: createWebHistory(),
  routes
});

// 路由守卫：已修复 Vue Router 的 next() 弃用警告
router.beforeEach((to, _from) => {
  const token = localStorage.getItem('token');
  
  // 如果去的是非登录/注册页，且没有 token，则打回登录页
  if (to.path !== '/login' && to.path !== '/register' && !token) {
    return '/login';
  }
  
  // 其他情况直接放行
  return true; 
});

export default router;