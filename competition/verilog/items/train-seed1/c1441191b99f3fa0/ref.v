module logic_08d46c (
    input clk,
    input rst_n,
    input en,
    input load,
    input [6:0] din,
    output reg [6:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 7'd68;
    else if (load) q <= din;
    else if (en) q <= {q[5:0], q[6]} ^ ({7{q[6]}} & 7'b0100100);
  end
endmodule
