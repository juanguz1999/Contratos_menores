/*
 * Decompiled with CFR 0.152.
 * 
 * Could not load the following classes:
 *  eu.europa.esig.dss.pdf.AnnotationBox
 *  eu.europa.esig.dss.pdf.visible.ImageResolution
 *  eu.europa.esig.dss.pdf.visible.VisualSignatureFieldAppearance
 */
package eu.europa.esig.dss.pdf.visible;

import eu.europa.esig.dss.pdf.AnnotationBox;
import eu.europa.esig.dss.pdf.visible.ImageResolution;
import eu.europa.esig.dss.pdf.visible.VisualSignatureFieldAppearance;

public class SignatureFieldDimensionAndPosition
implements VisualSignatureFieldAppearance {
    private float boxX = 0.0f;
    private float boxY = 0.0f;
    private float boxWidth = 0.0f;
    private float boxHeight = 0.0f;
    private float imageX = 0.0f;
    private float imageY = 0.0f;
    private float imageWidth = 0.0f;
    private float imageHeight = 0.0f;
    private float imageBoxX = 0.0f;
    private float imageBoxY = 0.0f;
    private float imageBoxWidth = 0.0f;
    private float imageBoxHeight = 0.0f;
    private float textX = 0.0f;
    private float textY = 0.0f;
    private float textWidth = 0.0f;
    private float textHeight = 0.0f;
    private float textBoxX = 0.0f;
    private float textBoxY = 0.0f;
    private float textBoxWidth = 0.0f;
    private float textBoxHeight = 0.0f;
    private String text = null;
    private float textSize = 0.0f;
    private int globalRotation;
    private ImageResolution imageResolution;

    public float getBoxX() {
        return this.boxX;
    }

    public void setBoxX(float boxX) {
        this.boxX = boxX;
    }

    public float getBoxY() {
        return this.boxY;
    }

    public void setBoxY(float boxY) {
        this.boxY = boxY;
    }

    public float getBoxWidth() {
        return this.boxWidth;
    }

    public void setBoxWidth(float boxWidth) {
        this.boxWidth = boxWidth;
    }

    public float getBoxHeight() {
        return this.boxHeight;
    }

    public void setBoxHeight(float boxHeight) {
        this.boxHeight = boxHeight;
    }

    public float getImageX() {
        return this.imageX;
    }

    public void setImageX(float imageX) {
        this.imageX = imageX;
    }

    public float getImageY() {
        return this.imageY;
    }

    public void setImageY(float imageY) {
        this.imageY = imageY;
    }

    public float getImageWidth() {
        return this.imageWidth;
    }

    public void setImageWidth(float imageWidth) {
        this.imageWidth = imageWidth;
    }

    public float getImageHeight() {
        return this.imageHeight;
    }

    public void setImageHeight(float imageHeight) {
        this.imageHeight = imageHeight;
    }

    public float getImageBoxX() {
        return this.imageBoxX;
    }

    public void setImageBoxX(float imageBoxX) {
        this.imageBoxX = imageBoxX;
    }

    public float getImageBoxY() {
        return this.imageBoxY;
    }

    public void setImageBoxY(float imageBoxY) {
        this.imageBoxY = imageBoxY;
    }

    public float getImageBoxWidth() {
        return this.imageBoxWidth;
    }

    public void setImageBoxWidth(float imageBoxWidth) {
        this.imageBoxWidth = imageBoxWidth;
    }

    public float getImageBoxHeight() {
        return this.imageBoxHeight;
    }

    public void setImageBoxHeight(float imageBoxHeight) {
        this.imageBoxHeight = imageBoxHeight;
    }

    public float getTextX() {
        return this.textX;
    }

    public void setTextX(float textX) {
        this.textX = textX;
    }

    public float getTextY() {
        return this.textY;
    }

    public void setTextY(float textY) {
        this.textY = textY;
    }

    public float getTextWidth() {
        return this.textWidth;
    }

    public void setTextWidth(float textWidth) {
        this.textWidth = textWidth;
    }

    public float getTextHeight() {
        return this.textHeight;
    }

    public void setTextHeight(float textHeight) {
        this.textHeight = textHeight;
    }

    public float getTextBoxX() {
        return this.textBoxX;
    }

    public void setTextBoxX(float textBoxX) {
        this.textBoxX = textBoxX;
    }

    public float getTextBoxY() {
        return this.textBoxY;
    }

    public void setTextBoxY(float textBoxY) {
        this.textBoxY = textBoxY;
    }

    public float getTextBoxWidth() {
        return this.textBoxWidth;
    }

    public void setTextBoxWidth(float textBoxWidth) {
        this.textBoxWidth = textBoxWidth;
    }

    public float getTextBoxHeight() {
        return this.textBoxHeight;
    }

    public void setTextBoxHeight(float textBoxHeight) {
        this.textBoxHeight = textBoxHeight;
    }

    public String getText() {
        return this.text;
    }

    public void setText(String text) {
        this.text = text;
    }

    public float getTextSize() {
        return this.textSize;
    }

    public void setTextSize(float textSize) {
        this.textSize = textSize;
    }

    public int getGlobalRotation() {
        return this.globalRotation;
    }

    public void setGlobalRotation(int globalRotation) {
        this.globalRotation = globalRotation;
    }

    public ImageResolution getImageResolution() {
        return this.imageResolution;
    }

    public void setImageResolution(ImageResolution imageResolution) {
        this.imageResolution = imageResolution;
    }

    public AnnotationBox getAnnotationBox() {
        return new AnnotationBox(this.boxX, this.boxY, this.boxX + this.boxWidth, this.boxY + this.boxHeight);
    }
}
