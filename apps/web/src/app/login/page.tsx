'use client';
import {useState} from 'react';
import {useRouter} from 'next/navigation';
import {authClient} from '@/lib/auth-client';
export default function Login() {
  const [email,setEmail]=useState(''); const [password,setPassword]=useState(''); const [error,setError]=useState(''); const router=useRouter();
  async function submit(e:React.FormEvent) {e.preventDefault(); const result=await authClient.signIn.email({email,password}); if(result.error) setError(result.error.message || 'Sign in failed'); else router.push('/dashboard');}
  return <main><div className="card"><h1>Sign in</h1><form onSubmit={submit}><input type="email" placeholder="Email" value={email} onChange={e=>setEmail(e.target.value)} required/><input type="password" placeholder="Password" value={password} onChange={e=>setPassword(e.target.value)} required/><button>Sign in</button></form><p>{error}</p><a href="/signup">Create account</a></div></main>;
}
