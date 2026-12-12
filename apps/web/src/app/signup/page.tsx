'use client';
import {useState} from 'react';
import {useRouter} from 'next/navigation';
import {authClient} from '@/lib/auth-client';
export default function Signup() {
  const [name,setName]=useState(''); const [email,setEmail]=useState(''); const [password,setPassword]=useState(''); const [error,setError]=useState(''); const router=useRouter();
  async function submit(e:React.FormEvent) {e.preventDefault(); const result=await authClient.signUp.email({name,email,password}); if(result.error) setError(result.error.message || 'Sign up failed'); else router.push('/dashboard');}
  return <main><div className="card"><h1>Create account</h1><form onSubmit={submit}><input placeholder="Name" value={name} onChange={e=>setName(e.target.value)} required/><input type="email" placeholder="Email" value={email} onChange={e=>setEmail(e.target.value)} required/><input type="password" placeholder="Password" value={password} onChange={e=>setPassword(e.target.value)} required minLength={8}/><button>Create account</button></form><p>{error}</p></div></main>;
}
