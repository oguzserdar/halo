module stage_9b8879 (
    input clk,
    input srst_n,
    input step,
    output reg [5:0] out
);
  always @(posedge clk) begin
    if (!srst_n) out <= 6'd57;
    else if (step) out <= {out[4:0], out[5]} ^ ({6{out[5]}} & 6'b001000);
  end
endmodule
