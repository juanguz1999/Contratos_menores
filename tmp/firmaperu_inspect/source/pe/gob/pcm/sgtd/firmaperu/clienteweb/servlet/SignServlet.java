/*
 * Decompiled with CFR 0.152.
 * 
 * Could not load the following classes:
 *  com.fasterxml.jackson.databind.ObjectMapper
 *  javax.servlet.ServletException
 *  javax.servlet.http.HttpServlet
 *  javax.servlet.http.HttpServletRequest
 *  javax.servlet.http.HttpServletResponse
 *  org.apache.commons.compress.archivers.ArchiveEntry
 *  org.apache.commons.compress.archivers.sevenz.SevenZArchiveEntry
 *  org.apache.commons.compress.archivers.sevenz.SevenZFile
 *  org.apache.commons.compress.archivers.sevenz.SevenZMethod
 *  org.apache.commons.compress.archivers.sevenz.SevenZOutputFile
 *  org.slf4j.Logger
 *  org.slf4j.LoggerFactory
 *  pe.gob.pcm.sgtd.firmaperu.clienteweb.common.Utils
 *  pe.gob.pcm.sgtd.firmaperu.lib.common.ClientUtils
 *  pe.gob.pcm.sgtd.firmaperu.lib.services.Signature
 */
package pe.gob.pcm.sgtd.firmaperu.clienteweb.servlet;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;
import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import org.apache.commons.compress.archivers.ArchiveEntry;
import org.apache.commons.compress.archivers.sevenz.SevenZArchiveEntry;
import org.apache.commons.compress.archivers.sevenz.SevenZFile;
import org.apache.commons.compress.archivers.sevenz.SevenZMethod;
import org.apache.commons.compress.archivers.sevenz.SevenZOutputFile;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import pe.gob.pcm.sgtd.firmaperu.clienteweb.common.Utils;
import pe.gob.pcm.sgtd.firmaperu.lib.common.ClientUtils;
import pe.gob.pcm.sgtd.firmaperu.lib.dto.SignatureParameters;
import pe.gob.pcm.sgtd.firmaperu.lib.services.Signature;

public class SignServlet
extends HttpServlet {
    private static final Logger logger = LoggerFactory.getLogger(SignServlet.class);

    protected void doGet(HttpServletRequest request, HttpServletResponse response) throws ServletException, IOException {
        this.setAccessControlHeaders(response);
        response.setContentType("application/json");
        response.setStatus(200);
        response.getWriter().println("{\"status\": \"ok\"}");
    }

    /*
     * Enabled force condition propagation
     * Lifted jumps to return sites
     */
    protected void doPost(HttpServletRequest request, HttpServletResponse response) throws ServletException, IOException {
        String status = null;
        try {
            String param = request.getParameter("param");
            if (param == null || param.equals("")) throw new Exception("Par\u00e1metro param incorrrecto.");
            byte[] decodedByteArray = Base64.getDecoder().decode(param);
            param = new String(decodedByteArray, StandardCharsets.UTF_8);
            ObjectMapper mapper = new ObjectMapper();
            Map map = (Map)mapper.readValue(param, Map.class);
            String paramUrl = (String)map.get("param_url");
            String paramToken = (String)map.get("param_token");
            String documentExtension = (String)map.get("document_extension");
            if (paramUrl == null || paramUrl.equals("")) {
                throw new Exception("Par\u00e1metro param_url incorrrecto.");
            }
            if (paramToken == null || paramToken.equals("")) {
                throw new Exception("Par\u00e1metro param_token incorrrecto.");
            }
            if (documentExtension == null || documentExtension.equals("")) {
                throw new Exception("Par\u00e1metro document_extension incorrrecto.");
            }
            documentExtension = documentExtension.replace(".", "").toLowerCase();
            SignatureParameters signatureParameters = ClientUtils.getParameters((String)paramUrl, (String)paramToken);
            if (signatureParameters == null) throw new Exception("No se puede obtener los par\u00e1metros de firma desde " + paramUrl);
            String tempDir = Utils.createTempDir();
            try {
                String documentToSignUrl = signatureParameters.getDocumentToSign();
                String imageToStampUrl = signatureParameters.getImageToStamp();
                File fileDocument = new File(tempDir, "document." + documentExtension);
                File origin = new File(tempDir, "origin");
                File destiny = new File(tempDir, "destiny");
                if (!ClientUtils.dowloadFile((String)documentToSignUrl, (String)fileDocument.getPath())) throw new Exception("No se pudo descargar el documento a firmar desde " + documentToSignUrl);
                signatureParameters.setDocumentToSign(fileDocument.getPath());
                if (signatureParameters.isBachtOperation()) {
                    origin.mkdirs();
                    destiny.mkdirs();
                    signatureParameters.setDocumentToSign(origin.getPath());
                    signatureParameters.setOutputDirectory(destiny.getPath());
                    logger.info("Descomprimiendo el archivo 7z " + fileDocument.getName());
                    SevenZFile sevenZFile = new SevenZFile(fileDocument);
                    SevenZArchiveEntry archiveEntry = sevenZFile.getNextEntry();
                    while (archiveEntry != null) {
                        logger.info(archiveEntry.getName());
                        File files = new File(origin.getPath(), archiveEntry.getName());
                        if (archiveEntry.isDirectory()) {
                            if (!files.exists()) {
                                files.mkdirs();
                            }
                        } else {
                            FileOutputStream out = new FileOutputStream(files.getPath());
                            byte[] content = new byte[(int)archiveEntry.getSize()];
                            sevenZFile.read(content, 0, content.length);
                            out.write(content);
                            out.close();
                        }
                        archiveEntry = sevenZFile.getNextEntry();
                    }
                    sevenZFile.close();
                }
                if (signatureParameters.getSignatureStyle() > 0 && signatureParameters.getSignatureStyle() < 4) {
                    File fileStamp = new File(tempDir, "stamp.png");
                    if (!ClientUtils.dowloadFile((String)imageToStampUrl, (String)fileStamp.getPath())) {
                        throw new Exception("No se pudo descargar la imagen de estampado desde " + imageToStampUrl);
                    }
                    signatureParameters.setImageToStamp(fileStamp.getPath());
                }
                signatureParameters.setVersion("1.1.0");
                Signature signature = null;
                try {
                    String token = signatureParameters.getToken();
                    if (token == null || token.equals("")) {
                        throw new Exception("El integrador no envi\u00f3 el par\u00e1metro de firma: token");
                    }
                    signature = new Signature(token);
                }
                catch (Exception e) {
                    throw new Exception(e.getMessage());
                }
                signature.sign(signatureParameters, "PC");
                boolean processOk = signature.isProcessOk();
                if (!processOk) throw new Exception("La operaci\u00f3n de firma digital fue cancelada.");
                String SignedDocumentPath = signature.getSignedDocumentPath();
                if (signatureParameters.isBachtOperation()) {
                    File file7z = new File(tempDir, "signed.7z");
                    File[] files = Utils.getDocumentsTosign((String)destiny.getPath(), null);
                    SevenZOutputFile output = null;
                    logger.info("Creando archivo 7z");
                    output = new SevenZOutputFile(file7z);
                    output.setContentCompression(SevenZMethod.LZMA2);
                    for (File signed : files) {
                        SevenZArchiveEntry entry = output.createArchiveEntry(signed, signed.getName());
                        output.putArchiveEntry((ArchiveEntry)entry);
                        FileInputStream input = new FileInputStream(signed);
                        byte[] b = new byte[1024];
                        int count = 0;
                        while ((count = input.read(b)) > 0) {
                            output.write(b, 0, count);
                        }
                        output.closeArchiveEntry();
                        input.close();
                    }
                    output.close();
                    logger.info("Archivo 7z creado");
                    SignedDocumentPath = file7z.getPath();
                }
                if (!ClientUtils.uploadFile((String)signatureParameters.getUploadDocumentSigned(), (String)SignedDocumentPath)) {
                    throw new Exception("No se pudo enviar el documnto firmado a " + signatureParameters.getUploadDocumentSigned());
                }
                Utils.deleteDir((String)tempDir, (boolean)true);
                status = "{\"status\": \"ok\"}";
            }
            catch (Exception e) {
                logger.error(e.getMessage());
                Utils.deleteDir((String)tempDir, (boolean)true);
                status = "{\"status\": \"cancel\",\"message\": \"" + e.getMessage() + "\"}";
            }
        }
        catch (Exception e) {
            logger.error(e.getMessage());
            status = "{\"status\": \"cancel\",\"message\": \"" + e.getMessage() + "\"}";
        }
        this.setAccessControlHeaders(response);
        response.setContentType("application/json");
        response.setStatus(200);
        response.getWriter().println(status);
    }

    private void setAccessControlHeaders(HttpServletResponse response) {
        response.setHeader("Access-Control-Allow-Origin", "*");
        response.setHeader("Access-Control-Allow-Methods", "GET, POST");
    }
}
