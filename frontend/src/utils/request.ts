import axios from 'axios';

const request = axios.create({
  baseURL: 'http://127.0.0.1:8000/api', // 指向 Django 后端
  timeout: 5000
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