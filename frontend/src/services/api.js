import axios from 'axios';import {mock} from '../config/appConfig';import {mockRequest} from '../mocks/mockApi';
export const client=axios.create({baseURL:import.meta.env.VITE_API_BASE_URL||'/api',withCredentials:true});
export async function request(method,path,body){if(mock)return mockRequest(method,path,body);try{const {data}=await client.request({method,url:path,data:body});if(!data.success)throw Error(data.message||'Request failed');return data.data;}catch(e){throw Error(e.response?.data?.message||(!e.response&&e.code?'Cannot connect to Flask backend.':e.message));}}
export const get=p=>request('GET',p);export const post=(p,b)=>request('POST',p,b);export const patch=(p,b)=>request('PATCH',p,b);
