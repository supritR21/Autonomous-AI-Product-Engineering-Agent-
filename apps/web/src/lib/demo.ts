import {Pool} from 'pg';

export const demoEnabled=()=>process.env.DEMO_MODE==='true';
export const demoEmail=(email:string)=>/^demo-[0-9a-f-]{36}@resolveai\.invalid$/.test(email);
export const demoRoles=['business_user','product_manager','engineer','admin'] as const;
export type DemoRole=typeof demoRoles[number];

const pool=new Pool({connectionString:process.env.AUTH_DATABASE_URL});

export async function demoMembership(userId:string){
  const result=await pool.query<{id:number;role:DemoRole}>(`SELECT o.id,m.role FROM organisations o JOIN memberships m ON m.organisation_id=o.id WHERE m.user_id=$1 AND o.name LIKE 'Demo Workspace %' LIMIT 1`,[userId]);
  return result.rows[0]||null;
}

export async function hasOrganisationMembership(userId:string){
  const result=await pool.query('SELECT 1 FROM memberships WHERE user_id=$1 LIMIT 1',[userId]);
  return result.rowCount===1;
}

export async function createDemoOrganisation(userId:string,id:string){
  const client=await pool.connect();
  try{await client.query('BEGIN');const org=await client.query<{id:number}>('INSERT INTO organisations (name) VALUES ($1) RETURNING id',[`Demo Workspace ${id}`]);await client.query('INSERT INTO memberships (organisation_id,user_id,role) VALUES ($1,$2,$3)',[org.rows[0].id,userId,'business_user']);await client.query('COMMIT');return org.rows[0].id}catch(error){await client.query('ROLLBACK');throw error}finally{client.release()}
}

export async function changeDemoRole(userId:string,orgId:number,role:DemoRole){
  const client=await pool.connect();
  try{await client.query('BEGIN');const updated=await client.query<{role:string}>(`UPDATE memberships SET role=$1 WHERE organisation_id=$2 AND user_id=$3 AND organisation_id IN (SELECT id FROM organisations WHERE name LIKE 'Demo Workspace %') RETURNING role`,[role,orgId,userId]);if(updated.rowCount!==1)throw Error('Demo membership unavailable');await client.query(`INSERT INTO audit_events (organisation_id,issue_id,actor_id,action,outcome,details,created_at) VALUES ($1,NULL,$2,'demo_role_switch','success',$3,NOW())`,[orgId,userId,JSON.stringify({role})]);await client.query('COMMIT')}catch(error){await client.query('ROLLBACK');throw error}finally{client.release()}
}
