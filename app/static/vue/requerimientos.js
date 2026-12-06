import{o as p,c as f,a,O as m,M as w,P as z,y as _,b as q,n as O,g as h,p as u,u as b,e as N,t as x,q as j,d as G,f as L}from"./shared-BFkY7G0F.js";import{s as E}from"./shared-CoAOWmFq.js";import{a as F,s as y}from"./shared-CyCUOpcO.js";import{b as U,B as M,f as H,q as R,k as W,s as $,P as D,p as J}from"./shared-DieuIX3e.js";import{s as K}from"./shared-DzUaI1U0.js";import"./shared-DxQduOKi.js";var A={name:"MinusIcon",extends:U};function Q(e){return ee(e)||Y(e)||X(e)||Z()}function Z(){throw new TypeError(`Invalid attempt to spread non-iterable instance.
In order to be iterable, non-array objects must have a [Symbol.iterator]() method.`)}function X(e,o){if(e){if(typeof e=="string")return C(e,o);var t={}.toString.call(e).slice(8,-1);return t==="Object"&&e.constructor&&(t=e.constructor.name),t==="Map"||t==="Set"?Array.from(e):t==="Arguments"||/^(?:Ui|I)nt(?:8|16|32)(?:Clamped)?Array$/.test(t)?C(e,o):void 0}}function Y(e){if(typeof Symbol<"u"&&e[Symbol.iterator]!=null||e["@@iterator"]!=null)return Array.from(e)}function ee(e){if(Array.isArray(e))return C(e)}function C(e,o){(o==null||o>e.length)&&(o=e.length);for(var t=0,r=Array(o);t<o;t++)r[t]=e[t];return r}function oe(e,o,t,r,c,n){return p(),f("svg",m({width:"14",height:"14",viewBox:"0 0 14 14",fill:"none",xmlns:"http://www.w3.org/2000/svg"},e.pti()),Q(o[0]||(o[0]=[a("path",{d:"M13.2222 7.77778H0.777778C0.571498 7.77778 0.373667 7.69584 0.227806 7.54998C0.0819442 7.40412 0 7.20629 0 7.00001C0 6.79373 0.0819442 6.5959 0.227806 6.45003C0.373667 6.30417 0.571498 6.22223 0.777778 6.22223H13.2222C13.4285 6.22223 13.6263 6.30417 13.7722 6.45003C13.9181 6.5959 14 6.79373 14 7.00001C14 7.20629 13.9181 7.40412 13.7722 7.54998C13.6263 7.69584 13.4285 7.77778 13.2222 7.77778Z",fill:"currentColor"},null,-1)])),16)}A.render=oe;var te=`
    .p-checkbox {
        position: relative;
        display: inline-flex;
        user-select: none;
        vertical-align: bottom;
        width: dt('checkbox.width');
        height: dt('checkbox.height');
    }

    .p-checkbox-input {
        cursor: pointer;
        appearance: none;
        position: absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        width: 100%;
        height: 100%;
        padding: 0;
        margin: 0;
        opacity: 0;
        z-index: 1;
        outline: 0 none;
        border: 1px solid transparent;
        border-radius: dt('checkbox.border.radius');
    }

    .p-checkbox-box {
        display: flex;
        justify-content: center;
        align-items: center;
        border-radius: dt('checkbox.border.radius');
        border: 1px solid dt('checkbox.border.color');
        background: dt('checkbox.background');
        width: dt('checkbox.width');
        height: dt('checkbox.height');
        transition:
            background dt('checkbox.transition.duration'),
            color dt('checkbox.transition.duration'),
            border-color dt('checkbox.transition.duration'),
            box-shadow dt('checkbox.transition.duration'),
            outline-color dt('checkbox.transition.duration');
        outline-color: transparent;
        box-shadow: dt('checkbox.shadow');
    }

    .p-checkbox-icon {
        transition-duration: dt('checkbox.transition.duration');
        color: dt('checkbox.icon.color');
        font-size: dt('checkbox.icon.size');
        width: dt('checkbox.icon.size');
        height: dt('checkbox.icon.size');
    }

    .p-checkbox:not(.p-disabled):has(.p-checkbox-input:hover) .p-checkbox-box {
        border-color: dt('checkbox.hover.border.color');
    }

    .p-checkbox-checked .p-checkbox-box {
        border-color: dt('checkbox.checked.border.color');
        background: dt('checkbox.checked.background');
    }

    .p-checkbox-checked .p-checkbox-icon {
        color: dt('checkbox.icon.checked.color');
    }

    .p-checkbox-checked:not(.p-disabled):has(.p-checkbox-input:hover) .p-checkbox-box {
        background: dt('checkbox.checked.hover.background');
        border-color: dt('checkbox.checked.hover.border.color');
    }

    .p-checkbox-checked:not(.p-disabled):has(.p-checkbox-input:hover) .p-checkbox-icon {
        color: dt('checkbox.icon.checked.hover.color');
    }

    .p-checkbox:not(.p-disabled):has(.p-checkbox-input:focus-visible) .p-checkbox-box {
        border-color: dt('checkbox.focus.border.color');
        box-shadow: dt('checkbox.focus.ring.shadow');
        outline: dt('checkbox.focus.ring.width') dt('checkbox.focus.ring.style') dt('checkbox.focus.ring.color');
        outline-offset: dt('checkbox.focus.ring.offset');
    }

    .p-checkbox-checked:not(.p-disabled):has(.p-checkbox-input:focus-visible) .p-checkbox-box {
        border-color: dt('checkbox.checked.focus.border.color');
    }

    .p-checkbox.p-invalid > .p-checkbox-box {
        border-color: dt('checkbox.invalid.border.color');
    }

    .p-checkbox.p-variant-filled .p-checkbox-box {
        background: dt('checkbox.filled.background');
    }

    .p-checkbox-checked.p-variant-filled .p-checkbox-box {
        background: dt('checkbox.checked.background');
    }

    .p-checkbox-checked.p-variant-filled:not(.p-disabled):has(.p-checkbox-input:hover) .p-checkbox-box {
        background: dt('checkbox.checked.hover.background');
    }

    .p-checkbox.p-disabled {
        opacity: 1;
    }

    .p-checkbox.p-disabled .p-checkbox-box {
        background: dt('checkbox.disabled.background');
        border-color: dt('checkbox.checked.disabled.border.color');
    }

    .p-checkbox.p-disabled .p-checkbox-box .p-checkbox-icon {
        color: dt('checkbox.icon.disabled.color');
    }

    .p-checkbox-sm,
    .p-checkbox-sm .p-checkbox-box {
        width: dt('checkbox.sm.width');
        height: dt('checkbox.sm.height');
    }

    .p-checkbox-sm .p-checkbox-icon {
        font-size: dt('checkbox.icon.sm.size');
        width: dt('checkbox.icon.sm.size');
        height: dt('checkbox.icon.sm.size');
    }

    .p-checkbox-lg,
    .p-checkbox-lg .p-checkbox-box {
        width: dt('checkbox.lg.width');
        height: dt('checkbox.lg.height');
    }

    .p-checkbox-lg .p-checkbox-icon {
        font-size: dt('checkbox.icon.lg.size');
        width: dt('checkbox.icon.lg.size');
        height: dt('checkbox.icon.lg.size');
    }
`,ne={root:function(o){var t=o.instance,r=o.props;return["p-checkbox p-component",{"p-checkbox-checked":t.checked,"p-disabled":r.disabled,"p-invalid":t.$pcCheckboxGroup?t.$pcCheckboxGroup.$invalid:t.$invalid,"p-variant-filled":t.$variant==="filled","p-checkbox-sm p-inputfield-sm":r.size==="small","p-checkbox-lg p-inputfield-lg":r.size==="large"}]},box:"p-checkbox-box",input:"p-checkbox-input",icon:"p-checkbox-icon"},re=M.extend({name:"checkbox",style:te,classes:ne}),ie={name:"BaseCheckbox",extends:K,props:{value:null,binary:Boolean,indeterminate:{type:Boolean,default:!1},trueValue:{type:null,default:!0},falseValue:{type:null,default:!1},readonly:{type:Boolean,default:!1},required:{type:Boolean,default:!1},tabindex:{type:Number,default:null},inputId:{type:String,default:null},inputClass:{type:[String,Object],default:null},inputStyle:{type:Object,default:null},ariaLabelledby:{type:String,default:null},ariaLabel:{type:String,default:null}},style:re,provide:function(){return{$pcCheckbox:this,$parentInstance:this}}};function v(e){"@babel/helpers - typeof";return v=typeof Symbol=="function"&&typeof Symbol.iterator=="symbol"?function(o){return typeof o}:function(o){return o&&typeof Symbol=="function"&&o.constructor===Symbol&&o!==Symbol.prototype?"symbol":typeof o},v(e)}function ae(e,o,t){return(o=ce(o))in e?Object.defineProperty(e,o,{value:t,enumerable:!0,configurable:!0,writable:!0}):e[o]=t,e}function ce(e){var o=le(e,"string");return v(o)=="symbol"?o:o+""}function le(e,o){if(v(e)!="object"||!e)return e;var t=e[Symbol.toPrimitive];if(t!==void 0){var r=t.call(e,o);if(v(r)!="object")return r;throw new TypeError("@@toPrimitive must return a primitive value.")}return(o==="string"?String:Number)(e)}function de(e){return pe(e)||be(e)||ue(e)||se()}function se(){throw new TypeError(`Invalid attempt to spread non-iterable instance.
In order to be iterable, non-array objects must have a [Symbol.iterator]() method.`)}function ue(e,o){if(e){if(typeof e=="string")return S(e,o);var t={}.toString.call(e).slice(8,-1);return t==="Object"&&e.constructor&&(t=e.constructor.name),t==="Map"||t==="Set"?Array.from(e):t==="Arguments"||/^(?:Ui|I)nt(?:8|16|32)(?:Clamped)?Array$/.test(t)?S(e,o):void 0}}function be(e){if(typeof Symbol<"u"&&e[Symbol.iterator]!=null||e["@@iterator"]!=null)return Array.from(e)}function pe(e){if(Array.isArray(e))return S(e)}function S(e,o){(o==null||o>e.length)&&(o=e.length);for(var t=0,r=Array(o);t<o;t++)r[t]=e[t];return r}var I={name:"Checkbox",extends:ie,inheritAttrs:!1,emits:["change","focus","blur","update:indeterminate"],inject:{$pcCheckboxGroup:{default:void 0}},data:function(){return{d_indeterminate:this.indeterminate}},watch:{indeterminate:function(o){this.d_indeterminate=o,this.updateIndeterminate()}},mounted:function(){this.updateIndeterminate()},updated:function(){this.updateIndeterminate()},methods:{getPTOptions:function(o){var t=o==="root"?this.ptmi:this.ptm;return t(o,{context:{checked:this.checked,indeterminate:this.d_indeterminate,disabled:this.disabled}})},onChange:function(o){var t=this;if(!this.disabled&&!this.readonly){var r=this.$pcCheckboxGroup?this.$pcCheckboxGroup.d_value:this.d_value,c;this.binary?c=this.d_indeterminate?this.trueValue:this.checked?this.falseValue:this.trueValue:this.checked||this.d_indeterminate?c=r.filter(function(n){return!W(n,t.value)}):c=r?[].concat(de(r),[this.value]):[this.value],this.d_indeterminate&&(this.d_indeterminate=!1,this.$emit("update:indeterminate",this.d_indeterminate)),this.$pcCheckboxGroup?this.$pcCheckboxGroup.writeValue(c,o):this.writeValue(c,o),this.$emit("change",o)}},onFocus:function(o){this.$emit("focus",o)},onBlur:function(o){var t,r;this.$emit("blur",o),(t=(r=this.formField).onBlur)===null||t===void 0||t.call(r,o)},updateIndeterminate:function(){this.$refs.input&&(this.$refs.input.indeterminate=this.d_indeterminate)}},computed:{groupName:function(){return this.$pcCheckboxGroup?this.$pcCheckboxGroup.groupName:this.$formName},checked:function(){var o=this.$pcCheckboxGroup?this.$pcCheckboxGroup.d_value:this.d_value;return this.d_indeterminate?!1:this.binary?o===this.trueValue:R(this.value,o)},dataP:function(){return H(ae({invalid:this.$invalid,checked:this.checked,disabled:this.disabled,filled:this.$variant==="filled"},this.size,this.size))}},components:{CheckIcon:F,MinusIcon:A}},he=["data-p-checked","data-p-indeterminate","data-p-disabled","data-p"],me=["id","value","name","checked","tabindex","disabled","readonly","required","aria-labelledby","aria-label","aria-invalid"],ke=["data-p"];function fe(e,o,t,r,c,n){var k=w("CheckIcon"),s=w("MinusIcon");return p(),f("div",m({class:e.cx("root")},n.getPTOptions("root"),{"data-p-checked":n.checked,"data-p-indeterminate":c.d_indeterminate||void 0,"data-p-disabled":e.disabled,"data-p":n.dataP}),[a("input",m({ref:"input",id:e.inputId,type:"checkbox",class:[e.cx("input"),e.inputClass],style:e.inputStyle,value:e.value,name:n.groupName,checked:n.checked,tabindex:e.tabindex,disabled:e.disabled,readonly:e.readonly,required:e.required,"aria-labelledby":e.ariaLabelledby,"aria-label":e.ariaLabel,"aria-invalid":e.invalid||void 0,onFocus:o[0]||(o[0]=function(){return n.onFocus&&n.onFocus.apply(n,arguments)}),onBlur:o[1]||(o[1]=function(){return n.onBlur&&n.onBlur.apply(n,arguments)}),onChange:o[2]||(o[2]=function(){return n.onChange&&n.onChange.apply(n,arguments)})},n.getPTOptions("input")),null,16,me),a("div",m({class:e.cx("box")},n.getPTOptions("box"),{"data-p":n.dataP}),[z(e.$slots,"icon",{checked:n.checked,indeterminate:c.d_indeterminate,class:O(e.cx("icon")),dataP:n.dataP},function(){return[n.checked?(p(),_(k,m({key:0,class:e.cx("icon")},n.getPTOptions("icon"),{"data-p":n.dataP}),null,16,["class","data-p"])):c.d_indeterminate?(p(),_(s,m({key:1,class:e.cx("icon")},n.getPTOptions("icon"),{"data-p":n.dataP}),null,16,["class","data-p"])):q("",!0)]})],16,ke)],16,he)}I.render=fe;const ve={class:"rq-vue-search"},xe={class:"rq-vue-field rq-vue-query"},ye={class:"rq-vue-toolbar"},ge=["aria-expanded"],qe={"aria-hidden":"true"},Ce={class:"rq-vue-hint"},Se={key:0,class:"rq-vue-clear",href:"/requerimientos"},we={key:0,id:"rq-vue-more",class:"rq-vue-more"},_e={class:"rq-vue-field"},$e={class:"rq-vue-field"},Ae={class:"rq-vue-field"},Ie={class:"rq-vue-check"},Pe={__name:"RequerimientosSearch",props:{options:{type:Object,required:!0}},setup(e){const o=e,t=h(o.options.q||""),r=h(o.options.clasificacion||""),c=h(o.options.year||"todos"),n=h(o.options.sort||"numero"),k=h(!!o.options.incluir_completados),s=h(!!o.options.modificados),P=G(()=>[...(o.options.years||[]).map(l=>({label:String(l),value:String(l)})),{label:"Todos los años",value:"todos"}]),V=[{label:"Todas",value:""},{label:"Servicios",value:"SER"},{label:"Bienes",value:"BIE"},{label:"Activos",value:"ACT"},{label:"Suministros",value:"SUM"}],B=[{label:"Número: mayor primero",value:"numero"},{label:"Número: menor primero",value:"numero_asc"},{label:"Aprobación más reciente",value:"fecha"},{label:"Monto: mayor primero",value:"monto"}];function T(){const l=new URLSearchParams;t.value.trim()&&l.set("q",t.value.trim()),r.value&&l.set("clasificacion",r.value),l.set("year",c.value||"todos"),l.set("sort",n.value||"numero"),k.value&&l.set("incluir_completados","true");const i=document.getElementById("rq-cargando");i&&(i.textContent="Consultando ERP…",i.classList.add("visible")),document.body.classList.add("rq-consultando"),window.location.assign("/requerimientos?"+l.toString())}return(l,i)=>(p(),f("form",{class:"rq-vue-card",role:"search","aria-label":"Buscar y filtrar requerimientos",onSubmit:j(T,["prevent"])},[a("div",ve,[a("div",xe,[i[6]||(i[6]=a("label",{for:"rq-vue-q"},"¿Qué requerimiento busca?",-1)),u(b(E),{id:"rq-vue-q",modelValue:t.value,"onUpdate:modelValue":i[0]||(i[0]=d=>t.value=d),type:"search",placeholder:"Número, descripción, área o solicitante",autocomplete:"off"},null,8,["modelValue"])]),u(b($),{type:"submit",label:"Buscar"})]),a("div",ye,[a("button",{type:"button",class:"rq-vue-toggle","aria-expanded":s.value,"aria-controls":"rq-vue-more",onClick:i[1]||(i[1]=d=>s.value=!s.value)},[N(x(s.value?"Ocultar filtros":"Más filtros")+" ",1),a("span",qe,x(s.value?"↑":"↓"),1)],8,ge),a("span",Ce,"Año "+x(c.value==="todos"?"todos":c.value),1),e.options.modificados?(p(),f("a",Se,"Limpiar búsqueda y filtros")):q("",!0)]),s.value?(p(),f("div",we,[a("div",_e,[i[7]||(i[7]=a("label",{for:"rq-vue-class"},"Clasificación",-1)),u(b(y),{id:"rq-vue-class",modelValue:r.value,"onUpdate:modelValue":i[2]||(i[2]=d=>r.value=d),options:V,"option-label":"label","option-value":"value"},null,8,["modelValue"])]),a("div",$e,[i[8]||(i[8]=a("label",{for:"rq-vue-year"},"Año",-1)),u(b(y),{id:"rq-vue-year",modelValue:c.value,"onUpdate:modelValue":i[3]||(i[3]=d=>c.value=d),options:P.value,"option-label":"label","option-value":"value"},null,8,["modelValue","options"])]),a("div",Ae,[i[9]||(i[9]=a("label",{for:"rq-vue-sort"},"Ordenar por",-1)),u(b(y),{id:"rq-vue-sort",modelValue:n.value,"onUpdate:modelValue":i[4]||(i[4]=d=>n.value=d),options:B,"option-label":"label","option-value":"value"},null,8,["modelValue"])]),a("label",Ie,[u(b(I),{modelValue:k.value,"onUpdate:modelValue":i[5]||(i[5]=d=>k.value=d),binary:"","input-id":"rq-vue-completed"},null,8,["modelValue"]),i[10]||(i[10]=a("span",null,"Incluir completados",-1))]),u(b($),{type:"submit",label:"Aplicar filtros",outlined:""})])):q("",!0)],32))}},g=document.getElementById("rq-vue-root");if(g)try{const e=JSON.parse(g.dataset.options||"{}"),o=L(Pe,{options:e});o.use(D,J),o.mount(g)}catch(e){console.error("No se pudieron cargar los filtros Vue.",e)}
