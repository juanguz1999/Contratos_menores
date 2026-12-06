/*
 * Decompiled with CFR 0.152.
 */
package pe.gob.pcm.sgtd.firmaperu.lib.dto;

import java.io.Serializable;

public class SignatureParameters
implements Serializable {
    private String signatureFormat = "";
    private String signatureLevel = "B";
    private String signaturePackaging = "";
    private String documentToSign = "";
    private String certificateFilter = ".*";
    private String webTsa = "";
    private String userTsa = "";
    private String passwordTsa = "";
    private String theme = "claro";
    private boolean visiblePosition = true;
    private String contactInfo = "";
    private String signatureReason = "";
    private boolean bachtOperation = false;
    private boolean oneByOne = true;
    private int signatureStyle = 0;
    private String imageToStamp = "";
    private int stampTextSize = 14;
    private int stampWordWrap = 37;
    private String role = "";
    private int stampPage = 1;
    private int positionx = 20;
    private int positiony = 20;
    private String uploadDocumentSigned = "";
    private boolean certificationSignature = false;
    private String token = "";
    private String webTsl = "https://iofe.indecopi.gob.pe/TSL/tsl-pe.xml";
    private boolean verifyTsl = true;
    private String outputDirectory = "";
    private String invocationMode = "";
    private String version = "";
    private int gd = 0;

    public String getSignatureFormat() {
        return this.signatureFormat;
    }

    public void setSignatureFormat(String string) {
        this.signatureFormat = string;
    }

    public String getSignatureLevel() {
        return this.signatureLevel;
    }

    public void setSignatureLevel(String string) {
        this.signatureLevel = string;
    }

    public String getSignaturePackaging() {
        return this.signaturePackaging;
    }

    public void setSignaturePackaging(String string) {
        this.signaturePackaging = string;
    }

    public String getDocumentToSign() {
        return this.documentToSign;
    }

    public void setDocumentToSign(String string) {
        this.documentToSign = string;
    }

    public String getCertificateFilter() {
        return this.certificateFilter;
    }

    public void setCertificateFilter(String string) {
        this.certificateFilter = string;
    }

    public String getWebTsa() {
        return this.webTsa;
    }

    public void setWebTsa(String string) {
        this.webTsa = string;
    }

    public String getUserTsa() {
        return this.userTsa;
    }

    public void setUserTsa(String string) {
        this.userTsa = string;
    }

    public String getPasswordTsa() {
        return this.passwordTsa;
    }

    public void setPasswordTsa(String string) {
        this.passwordTsa = string;
    }

    public String getTheme() {
        return this.theme;
    }

    public void setTheme(String string) {
        this.theme = string;
    }

    public boolean isVisiblePosition() {
        return this.visiblePosition;
    }

    public void setVisiblePosition(boolean bl) {
        this.visiblePosition = bl;
    }

    public String getContactInfo() {
        return this.contactInfo;
    }

    public void setContactInfo(String string) {
        this.contactInfo = string;
    }

    public String getSignatureReason() {
        return this.signatureReason;
    }

    public void setSignatureReason(String string) {
        this.signatureReason = string;
    }

    public boolean isBachtOperation() {
        return this.bachtOperation;
    }

    public void setBachtOperation(boolean bl) {
        this.bachtOperation = bl;
    }

    public boolean isOneByOne() {
        return this.oneByOne;
    }

    public void setOneByOne(boolean bl) {
        this.oneByOne = bl;
    }

    public int getSignatureStyle() {
        return this.signatureStyle;
    }

    public void setSignatureStyle(int n) {
        this.signatureStyle = n;
    }

    public String getImageToStamp() {
        return this.imageToStamp;
    }

    public void setImageToStamp(String string) {
        this.imageToStamp = string;
    }

    public int getStampTextSize() {
        return this.stampTextSize;
    }

    public void setStampTextSize(int n) {
        this.stampTextSize = n;
    }

    public int getStampWordWrap() {
        return this.stampWordWrap;
    }

    public void setStampWordWrap(int n) {
        this.stampWordWrap = n;
    }

    public String getRole() {
        return this.role;
    }

    public void setRole(String string) {
        this.role = string;
    }

    public int getStampPage() {
        return this.stampPage;
    }

    public void setStampPage(int n) {
        this.stampPage = n;
    }

    public int getPositionx() {
        return this.positionx;
    }

    public void setPositionx(int n) {
        this.positionx = n;
    }

    public int getPositiony() {
        return this.positiony;
    }

    public void setPositiony(int n) {
        this.positiony = n;
    }

    public String getUploadDocumentSigned() {
        return this.uploadDocumentSigned;
    }

    public void setUploadDocumentSigned(String string) {
        this.uploadDocumentSigned = string;
    }

    public boolean isCertificationSignature() {
        return this.certificationSignature;
    }

    public void setCertificationSignature(boolean bl) {
        this.certificationSignature = bl;
    }

    public String getToken() {
        return this.token;
    }

    public void setToken(String string) {
        this.token = string;
    }

    public String getWebTsl() {
        return this.webTsl;
    }

    public void setWebTsl(String string) {
        this.webTsl = string;
    }

    public boolean isVerifyTsl() {
        return this.verifyTsl;
    }

    public void setVerifyTsl(boolean bl) {
        this.verifyTsl = bl;
    }

    public String getOutputDirectory() {
        return this.outputDirectory;
    }

    public void setOutputDirectory(String string) {
        this.outputDirectory = string;
    }

    public String getInvocationMode() {
        return this.invocationMode;
    }

    public void setInvocationMode(String string) {
        this.invocationMode = string;
    }

    public String getVersion() {
        return this.version;
    }

    public void setVersion(String string) {
        this.version = string;
    }

    public int getGd() {
        return this.gd;
    }

    public void setGd(int n) {
        this.gd = n;
    }
}
