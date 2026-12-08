module logic_93d9a0 (
    input clk,
    input rst,
    input en,
    output reg [4:0] q
);
  always @(posedge clk) begin
    if (rst) q <= 5'd13;
    else if (en) q <= {q[3:0], q[4]} ^ ({5{q[4]}} & 5'b01000);
  end
endmodule
