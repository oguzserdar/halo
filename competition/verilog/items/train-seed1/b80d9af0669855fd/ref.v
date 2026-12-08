module engine_cd7cd2 (
    input clk,
    input srst,
    input step,
    output reg [5:0] out
);
  always @(posedge clk) begin
    if (srst) out <= 6'd15;
    else if (step) out <= {out[0], out[5:1]} ^ ({6{out[0]}} & 6'b000101);
  end
endmodule
