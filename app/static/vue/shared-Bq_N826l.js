import{B as g,a as v,f}from"./shared-raVTjohU.js";import{o as a,c as r,T as s,U as y,e as k,t as o,b as u,i as h,y as P,a as n,d as w,u as E,F as p,g as m}from"./shared-DxiG99s_.js";import{_ as S}from"./shared-DPaBTaUg.js";var B=`
    .p-progressbar {
        display: block;
        position: relative;
        overflow: hidden;
        height: dt('progressbar.height');
        background: dt('progressbar.background');
        border-radius: dt('progressbar.border.radius');
    }

    .p-progressbar-value {
        margin: 0;
        background: dt('progressbar.value.background');
    }

    .p-progressbar-label {
        color: dt('progressbar.label.color');
        font-size: dt('progressbar.label.font.size');
        font-weight: dt('progressbar.label.font.weight');
    }

    .p-progressbar-determinate .p-progressbar-value {
        height: 100%;
        width: 0%;
        position: absolute;
        display: none;
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
        transition: width 1s ease-in-out;
    }

    .p-progressbar-determinate .p-progressbar-label {
        display: inline-flex;
    }

    .p-progressbar-indeterminate .p-progressbar-value::before {
        content: '';
        position: absolute;
        background: inherit;
        inset-block-start: 0;
        inset-inline-start: 0;
        inset-block-end: 0;
        will-change: inset-inline-start, inset-inline-end;
        animation: p-progressbar-indeterminate-anim 2.1s cubic-bezier(0.65, 0.815, 0.735, 0.395) infinite;
    }

    .p-progressbar-indeterminate .p-progressbar-value::after {
        content: '';
        position: absolute;
        background: inherit;
        inset-block-start: 0;
        inset-inline-start: 0;
        inset-block-end: 0;
        will-change: inset-inline-start, inset-inline-end;
        animation: p-progressbar-indeterminate-anim-short 2.1s cubic-bezier(0.165, 0.84, 0.44, 1) infinite;
        animation-delay: 1.15s;
    }

    @keyframes p-progressbar-indeterminate-anim {
        0% {
            inset-inline-start: -35%;
            inset-inline-end: 100%;
        }
        60% {
            inset-inline-start: 100%;
            inset-inline-end: -90%;
        }
        100% {
            inset-inline-start: 100%;
            inset-inline-end: -90%;
        }
    }
    @-webkit-keyframes p-progressbar-indeterminate-anim {
        0% {
            inset-inline-start: -35%;
            inset-inline-end: 100%;
        }
        60% {
            inset-inline-start: 100%;
            inset-inline-end: -90%;
        }
        100% {
            inset-inline-start: 100%;
            inset-inline-end: -90%;
        }
    }

    @keyframes p-progressbar-indeterminate-anim-short {
        0% {
            inset-inline-start: -200%;
            inset-inline-end: 100%;
        }
        60% {
            inset-inline-start: 107%;
            inset-inline-end: -8%;
        }
        100% {
            inset-inline-start: 107%;
            inset-inline-end: -8%;
        }
    }
    @-webkit-keyframes p-progressbar-indeterminate-anim-short {
        0% {
            inset-inline-start: -200%;
            inset-inline-end: 100%;
        }
        60% {
            inset-inline-start: 107%;
            inset-inline-end: -8%;
        }
        100% {
            inset-inline-start: 107%;
            inset-inline-end: -8%;
        }
    }
`,T={root:function(i){var l=i.instance;return["p-progressbar p-component",{"p-progressbar-determinate":l.determinate,"p-progressbar-indeterminate":l.indeterminate}]},value:"p-progressbar-value",label:"p-progressbar-label"},D=g.extend({name:"progressbar",style:B,classes:T}),N={name:"BaseProgressBar",extends:v,props:{value:{type:Number,default:null},mode:{type:String,default:"determinate"},showValue:{type:Boolean,default:!0}},style:D,provide:function(){return{$pcProgressBar:this,$parentInstance:this}}},b={name:"ProgressBar",extends:N,inheritAttrs:!1,computed:{progressStyle:function(){return{width:this.value+"%",display:"flex"}},indeterminate:function(){return this.mode==="indeterminate"},determinate:function(){return this.mode==="determinate"},dataP:function(){return f({determinate:this.determinate,indeterminate:this.indeterminate})}}},V=["aria-valuenow","data-p"],C=["data-p"],F=["data-p"],$=["data-p"];function I(e,i,l,d,c,t){return a(),r("div",s({role:"progressbar",class:e.cx("root"),"aria-valuemin":"0","aria-valuenow":e.value,"aria-valuemax":"100","data-p":t.dataP},e.ptmi("root")),[t.determinate?(a(),r("div",s({key:0,class:e.cx("value"),style:t.progressStyle,"data-p":t.dataP},e.ptm("value")),[e.value!=null&&e.value!==0&&e.showValue?(a(),r("div",s({key:0,class:e.cx("label"),"data-p":t.dataP},e.ptm("label")),[y(e.$slots,"default",{},function(){return[k(o(e.value+"%"),1)]})],16,F)):u("",!0)],16,C)):t.indeterminate?(a(),r("div",s({key:1,class:e.cx("value"),"data-p":t.dataP},e.ptm("value")),null,16,$)):u("",!0)],16,V)}b.render=I;const j={key:0,class:"editor-entry__progress"},R=["aria-label"],q={key:2,class:"editor-entry__steps","aria-label":"Etapas de elaboración"},O={__name:"DocumentoEditorIntro",props:{manualWord:Boolean,editing:{type:Boolean,default:!1},backUrl:{type:String,required:!0},mode:{type:String,default:"create"},filled:{type:Number,default:0},total:{type:Number,default:0},completion:{type:Number,default:0}},setup(e){const i=e,l=m(()=>i.mode==="upload"?"Suba un documento preparado":i.editing?"Continúe su documento":"Elabore su documento"),d=m(()=>i.mode==="upload"?"Si ya tiene el TDR o EETT en PDF, registre sus datos y adjúntelo sin firmar. Podrá revisar el archivo antes de enviarlo a validación.":"Elija TDR para servicios o EETT para bienes. Complete la plantilla a su ritmo, guarde un borrador y revise el PDF antes de enviarlo.");return(c,t)=>(a(),h(S,{class:"documento-editor-intro",kicker:"DOCUMENTOS TÉCNICOS · TDR/EETT",title:l.value,description:d.value,"back-url":e.backUrl,"back-label":e.editing?"Volver al documento":"Volver a documentos","action-url":e.editing?"":e.mode==="upload"?"/tdr-eett/nuevo":"/tdr-eett/subir","action-label":e.mode==="upload"?"Elaborar desde cero":"Subir PDF existente"},{aside:P(()=>[e.manualWord?(a(),r("div",j,[...t[0]||(t[0]=[n("strong",null,"Versión Word",-1),n("span",null,"Revisión sobre el PDF",-1)])])):e.mode==="editor"?(a(),r("div",{key:1,class:"editor-entry__progress",role:"status","aria-label":`${e.filled} de ${e.total} apartados con información`},[n("strong",null,o(e.filled)+" de "+o(e.total),1),t[1]||(t[1]=n("span",null,"apartados con información",-1)),w(E(b),{value:e.completion,showValue:!1},null,8,["value"])],8,R)):(a(),r("ol",q,[e.mode==="upload"?(a(),r(p,{key:0},[t[2]||(t[2]=n("li",null,[n("span",null,"1"),n("div",null,[n("strong",null,"Identifique"),n("small",null,"Indique la contratación y los responsables.")])],-1)),t[3]||(t[3]=n("li",null,[n("span",null,"2"),n("div",null,[n("strong",null,"Adjunte"),n("small",null,"Seleccione el PDF sin firmar.")])],-1)),t[4]||(t[4]=n("li",null,[n("span",null,"3"),n("div",null,[n("strong",null,"Envíe"),n("small",null,"Inicie la validación y el flujo de firmas.")])],-1))],64)):(a(),r(p,{key:1},[t[5]||(t[5]=n("li",null,[n("span",null,"1"),n("div",null,[n("strong",null,"Elabore"),n("small",null,"Complete los apartados que correspondan.")])],-1)),t[6]||(t[6]=n("li",null,[n("span",null,"2"),n("div",null,[n("strong",null,"Revise"),n("small",null,"Compruebe el documento y su PDF.")])],-1)),t[7]||(t[7]=n("li",null,[n("span",null,"3"),n("div",null,[n("strong",null,"Envíe"),n("small",null,"Inicie la revisión y el flujo de firmas.")])],-1))],64))]))]),_:1},8,["title","description","back-url","back-label","action-url","action-label"]))}};export{O as _,b as s};
