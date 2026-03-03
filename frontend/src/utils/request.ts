import axios from 'axios';

const request = axios.create({
  // 这里的优先级是：生产环境配置 > 开发环境代理
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 5000,
});

// 请求拦截器：自动携带 Token
request.interceptors.request.use(
  config => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers['Authorization'] = `Token ${token}`;
    }
    return config;
  },
  error => Promise.reject(error)
);

export default request;