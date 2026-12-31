import { mount } from "svelte";
import "./app.css";
import "./lib/page";
import Window from "./Window.svelte";

mount(Window, { target: document.getElementById("app")! });
