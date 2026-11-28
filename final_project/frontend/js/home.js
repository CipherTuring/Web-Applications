import { getMe, logout, ROLE_LABEL } from "./api.js";

const $ = (id) => document.getElementById(id);

const me = await getMe();
if (!me) {
  location.replace("/");
} else {
  $("hello").textContent = `Hola, ${me.email.split("@")[0]}`;
  $("role").textContent = ROLE_LABEL[me.role] ?? me.role;
  $("role").classList.add(me.role);
  $("pseudonym").textContent = me.pseudonym_id;
  $("nav-admin").classList.toggle("hidden", me.role !== "admin");
  $("next-student").classList.toggle("hidden", me.role !== "student");
  $("next-professional").classList.toggle("hidden", me.role !== "professional");
}

$("logout").addEventListener("click", logout);
