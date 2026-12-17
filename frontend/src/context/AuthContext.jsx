import React,{createContext,useContext,useEffect,useState} from 'react';import {get,post} from '../services/api';
const Auth=createContext();export const useAuth=()=>useContext(Auth);
export function AuthProvider({children}){const [user,setUser]=useState(null),[loading,setLoading]=useState(true);useEffect(()=>{get('/auth/me').then(setUser).catch(()=>{}).finally(()=>setLoading(false))},[]);return <Auth.Provider value={{user,loading,login:async b=>{const u=await post('/auth/login',b);setUser(u);return u},logout:async()=>{await post('/auth/logout');setUser(null)}}}>{children}</Auth.Provider>}
