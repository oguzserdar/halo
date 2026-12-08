module gray_decode6 (
  input  [5:0] gray,
  output [5:0] bin
);
  assign bin[5] = gray[5];
  genvar i;
  generate
    for (i = 4; i >= 0; i = i - 1) begin : g
      assign bin[i] = bin[i + 1] ^ gray[i];
    end
  endgenerate
endmodule
